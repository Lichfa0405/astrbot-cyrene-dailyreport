# collector.py
import asyncio
from datetime import datetime
from pathlib import Path

from astrbot.api import logger

from .blocks import get_enabled_blocks
from .date_utils import get_festivals_dates, get_lunar_date_str


async def collect_report_data(config: dict) -> dict:
    """聚合所有启用板块的数据，返回给模板的 dict"""
    now = datetime.now()
    blocks = get_enabled_blocks(config)

    ctx = {
        "config": config,
        "now": now,
        "festivals": get_festivals_dates(),
    }

    # 并发抓取，单板块异常不影响其他
    results = await asyncio.gather(
        *[b.fetch(ctx, config.get(f"block_{b.meta.id}_cookie", b.meta.default_cookie)) for b in blocks],
        return_exceptions=True,
    )

    rendered_blocks = []
    for block, raw in zip(blocks, results):
        if isinstance(raw, Exception):
            logger.warning(f"[xilian] 板块 {block.meta.id} 抓取失败: {raw}")
            continue
        if raw is None:
            continue
        try:
            payload = block.to_template(raw)
        except Exception as e:
            logger.warning(f"[xilian] 板块 {block.meta.id} 数据转换失败: {e}")
            continue

        rendered_blocks.append({
            "id": block.meta.id,
            "title": block.meta.title,
            "icon": block.meta.icon,
            "layout": block.meta.layout,
            **payload,
        })

    return {
        "title": config.get("report_title", "昔涟日报"),
        "subtitle": config.get("report_subtitle", "把今天的好消息，轻轻装进信箱。"),
        "week": "星期" + "一二三四五六日"[now.weekday()],
        "date": now.strftime("%Y-%m-%d"),
        "zh_date": get_lunar_date_str(now.date()),
        "full_show": config.get("full_show", False),
        # 自定义：头像（本地路径或 URL，空则用内置昔涟立绘）、CSS 覆盖、背景图
        "avatar": _image_src(config.get("custom_avatar", "")),
        "bg_image": _image_src(config.get("custom_bg_image", "")),
        "custom_css": str(config.get("custom_css", "") or ""),
        "blocks": rendered_blocks,
    }


def _image_src(raw) -> str:
    """解析自定义图片配置（file 控件的路径列表 / URL 字符串 / 本地路径）。

    返回模板可用的图片地址；留空返回空字符串（模板回退到内置资源）。
    """
    if isinstance(raw, (list, tuple)):
        raw = raw[0] if raw else ""
    raw = str(raw or "").strip()
    if not raw:
        return ""
    if raw.startswith(("http://", "https://", "data:", "file://")):
        return raw
    # 本地路径：转成 file:// URI，保证 file:// 页面加载时相对路径不出错
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = Path.cwd() / p
    return p.resolve().as_uri()
