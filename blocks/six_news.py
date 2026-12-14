# blocks/six_news.py
from typing import Any

from astrbot.api import logger

from ..http_client import DEFAULT_HEADERS, AsyncHttpx
from ..models import SixData
from . import register
from .base import BaseBlock, BlockMeta


class SixNewsBlock(BaseBlock):
    meta = BlockMeta(
        id="six_news",
        title="60S读世界",
        icon="./res/icon/60.png",
        order=40,
        layout="full",
        default_enabled=False,   # 默认关闭，想开在配置里打开
    )

    ALAPI_URL = "https://v2.alapi.cn/api/zaobao"
    SIX_URL = "https://60s.viki.moe/?v2=1"
    SIX_BACKUP_URL = "https://60s.viki.moe/v2/60s"

    async def fetch(self, ctx: dict, cookie: str) -> list[str]:
        config = ctx.get("config", {})
        alapi_token = config.get("alapi_token", "")

        if alapi_token:
            try:
                return await self._get_alapi_data(alapi_token)
            except Exception as e:
                logger.warning(f"[xilian] alapi 失败，将尝试公共接口: {e}")

        headers = dict(DEFAULT_HEADERS)
        if cookie:
            headers["Cookie"] = cookie

        for url in (self.SIX_URL, self.SIX_BACKUP_URL):
            try:
                res = await AsyncHttpx.get(url, headers=headers)
                payload: Any = res.json()
                news = self._extract_news(payload)
                if news:
                    return news[:11]
            except Exception as e:
                logger.warning(f"[xilian] 60s 解析失败({url}): {e}")

        return []

    @staticmethod
    def _extract_news(payload: Any) -> list[str]:
        """从各种可能的响应结构里抽出新闻列表"""
        if not isinstance(payload, dict):
            return []

        # 结构 1: {"data": {"news": [...]}}
        data = payload.get("data")
        if isinstance(data, dict) and isinstance(data.get("news"), list):
            return [str(i) for i in data["news"] if i]

        # 结构 2: {"news": [...]}
        if isinstance(payload.get("news"), list):
            return [str(i) for i in payload["news"] if i]

        # 结构 3: 标准 SixData 模型
        try:
            model = SixData(**payload)
            return [str(i) for i in model.data.news if i]
        except Exception:
            return []

    async def _get_alapi_data(self, token: str) -> list[str]:
        payload = {"token": token, "format": "json"}
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        res = await AsyncHttpx.post(self.ALAPI_URL, data=payload, headers=headers)
        data = res.json()
        # alapi 出错时 code != 10000，抛异常让 fetch 回退到公共接口
        if not isinstance(data, dict) or data.get("code") != 10000:
            raise ValueError(f"alapi 返回异常: {str(data)[:120]}")
        news_items = (data.get("data") or {}).get("news", [])
        if not isinstance(news_items, list):
            raise TypeError("alapi 返回数据格式异常")
        return [str(i) for i in news_items if i][:11]

    def to_template(self, raw):
        return {"items": raw}


register(SixNewsBlock())
