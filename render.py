# render.py
from pathlib import Path
from typing import Any
from uuid import uuid4

from astrbot.api import logger

TEMPLATE_DIR = Path(__file__).parent / "templates" / "xilian_report"


async def render_report(data: dict[str, Any]) -> bytes:
    """把 data 渲染成 PNG 字节。

    优先使用 AstrBot 内置的文转图（若可用且渲染成功），
    失败时回退到 playwright 自行渲染。
    """
    viewport = {"width": 578, "height": 1885}

    # 1) AstrBot 内置渲染（需要 AstrBot 自带的文转图服务可用）
    try:
        from astrbot.core.utils.t2i import html_to_pic as _astrbot_html_to_pic

        result = await _astrbot_html_to_pic(
            template_path=str(TEMPLATE_DIR),
            template_name="main.html",
            templates={"data": data},
            pages={
                "viewport": viewport,
                "base_url": f"file://{TEMPLATE_DIR}",
            },
            wait=2,
        )
        if result:
            return result
        logger.warning("[xilian] AstrBot 内置渲染返回空，回退到 playwright")
    except ImportError:
        logger.debug("[xilian] 当前 AstrBot 版本无内置文转图，使用 playwright")
    except Exception as e:
        logger.warning(f"[xilian] AstrBot 内置渲染失败，回退到 playwright: {e}")

    # 2) playwright 兜底
    return await _render_with_playwright(data, viewport)


async def _render_with_playwright(data: dict, viewport: dict) -> bytes:
    from jinja2 import Environment, FileSystemLoader, select_autoescape
    from playwright.async_api import async_playwright

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    html = env.get_template("main.html").render(data=data)

    # 把渲染后的 HTML 写到模板目录，用 file:// 加载，相对路径才能命中。
    # 用唯一文件名避免并发渲染互相覆盖。
    tmp_html = TEMPLATE_DIR / f"_render_tmp_{uuid4().hex[:8]}.html"
    tmp_html.write_text(html, encoding="utf-8")

    browser = None
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(args=["--no-sandbox"])
            try:
                page = await browser.new_page(
                    viewport={"width": viewport["width"], "height": viewport["height"]}
                )
                await page.goto(tmp_html.resolve().as_uri(), wait_until="networkidle")
                await page.wait_for_timeout(2000)
                # 只截 .wrapper 元素，自动按内容高度
                element = await page.query_selector(".wrapper")
                if element is None:
                    raise RuntimeError("页面中找不到 .wrapper 元素，渲染失败")
                return await element.screenshot()
            finally:
                await browser.close()
    except Exception:
        logger.exception("[xilian] playwright 渲染失败")
        raise
    finally:
        tmp_html.unlink(missing_ok=True)

