# main.py
import asyncio
import random
import re
from datetime import datetime
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.message_components import Image, Plain
from astrbot.api.star import Context, Star, register

from .collector import collect_report_data
from .db import (
    get_all_group_configs,
    get_group_config,
    init_db,
    set_group_enabled,
)
from .render import render_report

try:
    from astrbot.api.util import get_astrbot_data_path
except ImportError:  # AstrBot < 4.30
    from astrbot.core.utils.astrbot_path import get_astrbot_data_path

# 持久化数据放在 AstrBot 数据目录，避免插件更新/重装时被覆盖
DATA_DIR = Path(get_astrbot_data_path()) / "plugin_data" / "astrbot_plugin_xilian_report"
CACHE_DIR = DATA_DIR / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

_GROUP_ID_RE = re.compile(r":GroupMessage:(\d+)")


@register(
    "astrbot_plugin_xilian_report",
    "Lichfa0405",
    "昔涟日报 - 聚合B站热点 / IT资讯 / 节日倒计时 / 一言",
    "1.1.0",
    "参考 Ubot/ubot-plugin-wwreport 重写的模块化日报插件",
)
class XilianReportPlugin(Star):
    def __init__(self, context: Context, config: dict | None = None):
        super().__init__(context)
        self.config = config or {}
        self._bg_task: asyncio.Task | None = None
        # 缓存当前平台实例的 UMO 前缀（如 "aiocqhttp" / "qq_official"），
        # 主动推送时动态拼接，避免硬编码平台导致非 OneBot 平台推送失败
        self._umo_prefix: str = ""
        self._umo_prefix_tried = False

    async def initialize(self):
        await init_db(DATA_DIR)
        self._bg_task = asyncio.create_task(self._scheduler_loop())
        logger.info("[xilian] 昔涟日报插件已启动")

    async def terminate(self):
        if self._bg_task:
            self._bg_task.cancel()
            try:
                await self._bg_task
            except asyncio.CancelledError:
                pass

    # ---------------- 平台适配 ----------------
    async def _detect_umo_prefix(self, event: AstrMessageEvent | None = None):
        """探测当前平台实例的 UMO 前缀。

        优先从最近一次群消息事件里取；否则从平台管理器里找第一个
        群聊平台适配器。结果缓存，失败不缓存以便下次重试。
        """
        if event is not None:
            umo = getattr(event, "unified_msg_origin", "") or ""
            if umo and ":" in umo:
                self._umo_prefix = umo.split(":", 1)[0]
                self._umo_prefix_tried = True
                return self._umo_prefix

        if self._umo_prefix_tried and self._umo_prefix:
            return self._umo_prefix

        prefix = ""
        try:
            pm = self.context._platform_manager  # AstrBot 内部 API，稳定可用
            for platform in getattr(pm, "platform_insts", []) or []:
                candidate = getattr(platform, "id", "")
                if candidate:
                    prefix = candidate
                    break
        except Exception as e:
            logger.debug(f"[xilian] 探测平台实例失败: {e}")

        if prefix:
            logger.info(f"[xilian] 使用平台实例前缀: {prefix}")
        else:
            logger.warning("[xilian] 未能探测到平台实例，主动推送将不可用")
        self._umo_prefix = prefix
        self._umo_prefix_tried = True
        return prefix

    # ---------------- 定时调度（轮询，30 秒一次） ----------------
    async def _scheduler_loop(self):
        last_pregen_date = None
        last_push_date = None
        last_self_check_minute = None

        while True:
            try:
                now = datetime.now()
                today = now.date()

                # 00:01 预生成
                if now.hour == 0 and now.minute >= 1 and last_pregen_date != today:
                    last_pregen_date = today
                    try:
                        await self._get_report_image(force_refresh=True)
                        logger.info("[xilian] 预生成日报成功")
                    except Exception as e:
                        logger.warning(f"[xilian] 预生成失败: {e}")

                # 08:01 自动推送（>=1 分钟窗口内只推一次，靠 last_push_date 去重）
                if (
                    self.config.get("auto_send", True)
                    and now.hour == 8
                    and now.minute >= 1
                    and last_push_date != today
                ):
                    last_push_date = today
                    await self._broadcast("每日定时推送")

                # 自检
                sc_h = int(self.config.get("self_check_hour", 7))
                sc_m = int(self.config.get("self_check_minute", 45))
                key = (today, now.hour, now.minute)
                if now.hour == sc_h and now.minute == sc_m and key != last_self_check_minute:
                    last_self_check_minute = key
                    await self._run_self_check("每日定时自检", notify=True)

                await asyncio.sleep(30)
            except asyncio.CancelledError:
                return
            except Exception as e:
                logger.error(f"[xilian] 调度循环异常: {e}")
                await asyncio.sleep(60)

    # ---------------- 核心 ----------------
    async def _get_report_image(self, force_refresh: bool = False) -> Path:
        """生成（或复用缓存的）今日日报图片，返回缓存文件路径"""
        today = datetime.now().date()
        cache_file = CACHE_DIR / f"{today}.png"

        if not force_refresh and cache_file.exists():
            return cache_file

        data = await collect_report_data(self.config)
        image_bytes = await render_report(data)
        cache_file.write_bytes(image_bytes)
        return cache_file

    async def _broadcast(self, reason: str, notify: bool = True):
        configs = await get_all_group_configs(enabled_only=True)
        if not configs:
            return {"success": [], "fail": []}

        prefix = self._umo_prefix or await self._detect_umo_prefix()
        if not prefix:
            msg = "无法确定平台实例，推送取消"
            logger.error(f"[xilian] {msg}")
            if notify:
                await self._notify_summary(f"[昔涟日报] {msg}")
            return {"success": [], "fail": [(c["group_id"], msg) for c in configs]}

        try:
            cache_file = await self._get_report_image()
        except Exception as e:
            logger.error(f"[xilian] 生成图片失败: {e}")
            return {"success": [], "fail": [(c["group_id"], str(e)) for c in configs]}

        success, fail = [], []
        for cfg in configs:
            gid = int(cfg["group_id"])
            try:
                umo = f"{prefix}:GroupMessage:{gid}"
                chain = MessageChain([Image.fromFileSystem(str(cache_file))])
                await self.context.send_message(umo, chain)
                success.append(gid)
                await asyncio.sleep(random.randint(1, 3))
            except Exception as e:
                fail.append((gid, str(e)[:80]))

        if notify:
            await self._notify_summary(
                f"[昔涟日报] {reason}\n"
                f"目标群: {len(configs)} 成功: {len(success)} 失败: {len(fail)}\n"
                + ("失败: " + "; ".join(f"{g}({e})" for g, e in fail[:12]) if fail else "")
            )
        return {"success": success, "fail": fail}

    async def _notify_summary(self, text: str):
        prefix = self._umo_prefix or await self._detect_umo_prefix()
        if not prefix:
            return

        if self.config.get("notify_superuser", True):
            try:
                cfg = self.context.get_config() or {}
                admins = cfg.get("admins_id", []) or []
                for admin_id in admins:
                    umo = f"{prefix}:FriendMessage:{admin_id}"
                    await self.context.send_message(umo, MessageChain([Plain(text)]))
            except Exception as e:
                logger.warning(f"[xilian] 私聊通知管理员失败: {e}")

        gid = self.config.get("notify_group_id")
        if gid:
            try:
                umo = f"{prefix}:GroupMessage:{gid}"
                await self.context.send_message(umo, MessageChain([Plain(text)]))
            except Exception as e:
                logger.warning(f"[xilian] 通知群 {gid} 失败: {e}")

    async def _run_self_check(self, reason: str, notify: bool = True) -> str:
        all_cfgs = await get_all_group_configs(enabled_only=False)
        enabled = sum(1 for c in all_cfgs if c["enabled"])
        text = (
            f"[昔涟日报自检] {reason}\n"
            f"入库群记录: {len(all_cfgs)}\n"
            f"启用推送群: {enabled}"
        )
        if notify:
            await self._notify_summary(text)
        return text

    # ---------------- 命令 ----------------
    @filter.command("昔涟日报", alias={"小爱日报", "ww日报", "日报"})
    async def cmd_report(self, event: AstrMessageEvent):
        """查看今日昔涟日报"""
        # 顺手记录平台前缀，供主动推送使用
        await self._detect_umo_prefix(event)
        try:
            cache_file = await self._get_report_image(force_refresh=True)
            yield event.image_result(str(cache_file))
        except Exception as e:
            logger.exception("[xilian] 生成日报失败")
            yield event.plain_result(f"日报生成失败: {e}")

    @filter.command("日报帮助")
    async def cmd_help(self, event: AstrMessageEvent):
        yield event.plain_result(
            "昔涟日报指令表\n"
            "1. 昔涟日报 / 日报 —— 查看今日日报\n"
            "2. 日报帮助 —— 查看本指令表\n"
            "3. 日报状态 <群号...> —— 开启推送（管理员）\n"
            "4. 日报状态 --close <群号...> —— 关闭推送（管理员）\n"
            "5. 测试推送日报 —— 对所有已开启群测试推送（管理员）\n"
            "6. 日报自检 —— 自检（管理员）\n"
            "7. 重置日报 —— 清缓存（管理员）"
        )

    @filter.command("日报状态")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def cmd_status(self, event: AstrMessageEvent):
        """用法: 日报状态 [--close] 123456 789012；不带参数时显示当前群推送状态"""
        args = event.message_str.split()[1:]
        close = "--close" in args
        gids = [a for a in args if a != "--close"]

        # 不带群号参数：显示当前会话（群）的推送状态
        if not gids:
            gid = self._extract_group_id(event)
            if not gid:
                yield event.plain_result("请在群聊中使用，或直接带上群号参数。")
                return
            await self._detect_umo_prefix(event)
            cfg = await get_group_config(gid)
            state = "已开启" if cfg and cfg["enabled"] else "未开启"
            yield event.plain_result(f"当前群 {gid} 日报推送: {state}")
            return

        # 在群里使用时，把触发消息里的群号自动入库，方便管理员直接开关当前群
        trigger_gid = self._extract_group_id(event)
        if trigger_gid and trigger_gid not in [int(g) for g in gids if g.isdigit()]:
            gids.append(str(trigger_gid))

        updated = []
        for g in gids:
            try:
                gid = int(g)
            except ValueError:
                continue
            await set_group_enabled(gid, not close)
            updated.append(gid)
        if not updated:
            yield event.plain_result("没有有效的群号。用法: 日报状态 [--close] <群号...>")
            return
        yield event.plain_result(f"已{'关闭' if close else '开启'}群组日报: {updated}")

    @staticmethod
    def _extract_group_id(event: AstrMessageEvent) -> int | None:
        """从事件里提取群号，拿不到返回 None"""
        try:
            gid = event.get_group_id()
            if gid:
                return int(gid)
        except Exception as e:
            logger.debug(f"[xilian] get_group_id 失败: {e}")
        try:
            m = _GROUP_ID_RE.search(event.unified_msg_origin or "")
            if m:
                return int(m.group(1))
        except Exception as e:
            logger.debug(f"[xilian] 从 UMO 提取群号失败: {e}")
        return None

    @filter.command("测试推送日报")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def cmd_test_push(self, event: AstrMessageEvent):
        await self._detect_umo_prefix(event)
        yield event.plain_result("测试推送已启动...")
        result = await self._broadcast("手动测试推送")
        yield event.plain_result(
            f"测试推送完成: 成功 {len(result['success'])}，失败 {len(result['fail'])}"
        )

    @filter.command("日报自检")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def cmd_self_check(self, event: AstrMessageEvent):
        text = await self._run_self_check("手动自检", notify=True)
        yield event.plain_result(text)

    @filter.command("重置日报")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def cmd_reset(self, event: AstrMessageEvent):
        today = datetime.now().date()
        file = CACHE_DIR / f"{today}.png"
        if file.exists():
            file.unlink()
        yield event.plain_result("昔涟日报缓存已重置！")
