# 昔涟日报 · astrbot_plugin_xilian_report

AstrBot 的聚合日报插件。每天定时生成一张粉色调的日报图片，推送到指定群聊。

参考 [Ubot/ubot-plugin-wwreport](https://github.com/UsotsukiKaze/Ubot) 的设计重写，代码层重构成"板块化 + 配置驱动"架构，方便长期扩展。

---

## 特性

- **一张图聚合多个信息源**：节日倒计时 / B站热点 / IT资讯 / 60S读世界 / 今日一言
- **板块化架构**：每个板块独立实现，可单独开关、可配置 Cookie
- **定时推送**：每天 08:01 自动推送到已开启的群（用 `日报状态` 命令开关）
- **多平台适配**：自动探测当前平台实例，支持 OneBot v11 / NapCat / QQ官方等
- **渲染独立**：图片渲染失败不影响主流程，缓存命中直接返回
- **数据持久化**：数据库与缓存存放在 AstrBot 的 `plugin_data` 目录，插件更新/重装不丢数据

---

## 安装

### 方式 1：插件市场 / WebUI 安装（推荐）

在 AstrBot WebUI 的插件市场搜索「昔涟日报」安装，或直接上传 zip。

### 方式 2：手动安装

```bash
pip install -r requirements.txt
playwright install --with-deps chromium
```

> **注意**：AstrBot 已自带 `httpx`、`pydantic`、`jinja2`、`playwright`，所以 `requirements.txt` 里**不要**再声明它们，否则每次启动 AstrBot 都会重新下载（playwright 的 wheel 有 48MB）。

将整个插件目录放到 AstrBot 的插件目录下：

```
<AstrBot>/data/plugins/astrbot_plugin_xilian_report/
```

重启 AstrBot 或在 WebUI 里重载插件。

---

## 目录结构

```
astrbot_plugin_xilian_report/
├── main.py                # 插件入口：命令、定时调度、推送
├── collector.py           # 数据聚合：并发调用各板块
├── render.py              # HTML → PNG 渲染
├── date_utils.py          # 节日倒计时 / 农历日期计算
├── http_client.py         # 带重试的 HTTP 客户端
├── db.py                  # 群配置存储（SQLite）
├── models.py              # Pydantic 数据模型
├── blocks/                # 各板块实现
│   ├── base.py            # 板块基类 BlockMeta / BaseBlock
│   ├── __init__.py        # 注册表
│   ├── festival.py        # 节日倒计时
│   ├── bili_hot.py        # B站热点
│   ├── it_news.py         # IT资讯
│   ├── six_news.py        # 60S读世界
│   └── hitokoto.py        # 今日一言
├── templates/xilian_report/   # 渲染模板
│   ├── main.html
│   ├── main.css
│   └── res/                   # 字体、图标、立绘
├── _conf_schema.json      # 配置 schema
├── metadata.yaml          # 插件元数据
├── logo.png               # 插件 Logo
├── LICENSE                # MIT 许可
├── THIRD_PARTY_NOTICES.md # 第三方字体/资源声明
└── requirements.txt
```

> 运行时数据（数据库、图片缓存）存放在 AstrBot 数据目录的
> `plugin_data/astrbot_plugin_xilian_report/` 下，不在插件目录内。

---

## 命令

| 命令 | 权限 | 说明 |
|---|---|---|
| `/日报` 或 `/昔涟日报` | 所有人 | 生成并发送日报图片 |
| `/日报帮助` | 所有人 | 查看指令列表 |
| `/日报状态` | 管理员 | 显示当前群推送状态；在群内使用时也可开关本群推送 |
| `/日报状态 <群号...>` | 管理员 | 开启指定群推送 |
| `/日报状态 --close <群号...>` | 管理员 | 关闭指定群推送 |
| `/测试推送日报` | 管理员 | 立即对所有已开启群测试推送一次 |
| `/日报自检` | 管理员 | 查看数据库和推送状态 |
| `/重置日报` | 管理员 | 清除今日缓存 |

---

## 配置

全部通过 AstrBot WebUI 的「插件配置」页面调整。

### 基础

| 项 | 默认 | 说明 |
|---|---|---|
| `report_title` | `昔涟日报` | 顶部大标题 |
| `report_subtitle` | `把今天的好消息，轻轻装进信箱。` | 副标题 |
| `full_show` | `false` | 是否完整显示长文本（关闭则单行截断） |
| `alapi_token` | 空 | ALAPI Token（用于 60S 板块，可选） |

### 定时推送

| 项 | 默认 | 说明 |
|---|---|---|
| `auto_send` | `true` | 是否开启每日 08:01 定时推送 |
| `notify_superuser` | `true` | 推送完成后私聊管理员 |
| `notify_group_id` | `0` | 推送结果通知群号（留空不通知） |
| `self_check_hour` / `self_check_minute` | `7` / `45` | 每日自检时间 |

### 推送目标怎么管理

推送目标**不在配置文件里**，而是通过命令按群开关（存 SQLite，重启不丢）：

1. 机器人所在群里发 `/日报状态`（管理员）→ 开启本群每日推送
2. 或带上群号批量操作：`/日报状态 1102322910 1102322911`
3. 关闭：`/日报状态 --close <群号...>`
4. `/测试推送日报` 立即对所有已开启群推送一次验证

平台实例无需配置：插件会自动探测当前 AstrBot 实例的平台前缀
（OneBot v11 / NapCat / QQ官方等都支持）。

### 外观自定义（1.2.0+）

全部在 WebUI 插件配置页完成，不用改代码：

| 项 | 说明 |
|---|---|
| `custom_avatar` | 自定义头像：上传 png/jpg 或填图片 URL，替换左上角昔涟立绘；留空用内置立绘 |
| `custom_bg_image` | 自定义背景图：上传 png/jpg 或填 URL，替换默认粉色背景 |
| `custom_css` | 自定义 CSS 覆盖（代码编辑器）：追加在日报样式之后，可覆盖任意样式 |

`custom_css` 常用示例：

```css
/* 换主题色 */
.wrapper { background-color: #d8ecff; }
.ww-title { color: #2f6fb0; }

/* 调标题大小 */
.ww-title { font-size: 52px; }

/* 隐藏某个板块 */
.three-border { display: none; }
```

> 改完配置后发一次 `/重置日报` 再 `/日报` 即可看到新效果（清掉当日缓存）。

### 板块开关

每个板块都有 `block_<id>_enabled` 和 `block_<id>_cookie` 两个配置项。

| 板块 | 前缀 | 默认开启 | 是否需要 Cookie |
|---|---|---|---|
| 节日倒计时 | `block_festival_` | ✅ | ❌ |
| B站热点 | `block_bili_hot_` | ✅ | 可选 |
| IT资讯 | `block_it_news_` | ✅ | 可选 |
| 60S读世界 | `block_six_news_` | ❌ | 可选 |
| 今日一言 | `block_hitokoto_` | ✅ | ❌ |

> **关于 Cookie**：默认所有数据源都是公开接口，留空即可。只有在遇到限流、返回空数据、或想要个性化内容时，才需要填写。

---

## 加一个新板块

板块通过写代码扩展（继承 `BaseBlock`）：

1. 在 `blocks/` 下新建 `xxx.py`，继承 `BaseBlock`
2. 实现 `fetch(ctx, cookie)` 和 `to_template(raw)`
3. 在 `blocks/__init__.py` 末尾加 `from . import xxx`
4. 在 `_conf_schema.json` 加 `block_xxx_enabled` 和 `block_xxx_cookie`

**最小示例**：

```python
from .base import BaseBlock, BlockMeta
from . import register
from ..http_client import AsyncHttpx, DEFAULT_HEADERS


class MyBlock(BaseBlock):
    meta = BlockMeta(
        id="my_block",
        title="自定义板块",
        icon="./res/icon/hitokoto.png",
        order=60,
        layout="full",
    )

    async def fetch(self, ctx, cookie):
        headers = dict(DEFAULT_HEADERS)
        if cookie:
            headers["Cookie"] = cookie
        res = await AsyncHttpx.get("https://example.com/api", headers=headers)
        return res.json().get("items", [])[:10]

    def to_template(self, raw):
        return {"items": raw}


register(MyBlock())
```

---

## 常见问题

### 图片是纯文本，没样式

1. 删掉 `data/cache/*.png` 缓存重试
2. 确认 `render.py` 用的是 `page.goto("file://...")` 而不是 `set_content`
3. 检查 `templates/xilian_report/res/` 下的字体、图标是否齐全

### 报 `Executable doesn't exist at ...chromium-xxxx`

Playwright 的 Chromium 没装：

```bash
playwright install --with-deps chromium
```

用 AstrBot 环境里的 playwright：

```bash
sudo /root/.local/share/uv/tools/astrbot/bin/playwright install --with-deps chromium
```

国内慢的话换镜像：

```bash
sudo env PLAYWRIGHT_DOWNLOAD_HOST=https://cdn.npmmirror.com/binaries/playwright \
  /root/.local/share/uv/tools/astrbot/bin/playwright install chromium
```

### 报 `libnss3.so: cannot open shared object file`

系统库缺失，跑一次：

```bash
playwright install-deps chromium
```

### 修改子模块（如 `render.py`、`blocks/*.py`）后重载无效

AstrBot 的「重载插件」**不会**重新加载子模块，只重新加载主模块。改了子模块必须**重启 AstrBot 进程**：

```bash
sudo pkill -f "astrbot run"
```

如果 AstrBot 用 guardian 管理，会自动拉起新进程。

### 推送失败 / 提示找不到平台

1.1.0 起插件会自动探测平台实例前缀，一般无需配置。若仍失败：

1. 看 AstrBot 日志里 `[xilian] 使用平台实例前缀: xxx` 是否正确
2. 确认机器人在目标群里、且该群已用 `/日报状态` 开启推送
3. 用 `/测试推送日报` 手动验证一次

### 推送 2 分钟后还没收到

看日志：

```bash
sudo tail -50 /var/log/astrbot/astrbot.log | grep -iE "xilian|push"
```

- `目标群: 1 成功: 1` → 已发送，QQ 那边可能延迟
- `目标群: 1 成功: 0 失败: 1` → 发送失败，看失败详情
- 完全没 `[xilian]` → 定时任务没触发，检查 WebUI 配置里 `auto_send` 是否开启

---

## 更新 / 维护

### 版本号

每次发版改 `metadata.yaml` 的 `version` 字段：

| 改动类型 | 版本变化示例 |
|---|---|
| 修 bug、调样式 | `1.1.0` → `1.1.1` |
| 加功能（新板块、新推送） | `1.1.3` → `1.2.0` |
| 大重构、不兼容旧配置 | `1.9.5` → `2.0.0` |

### 打包上传

插件市场要求 zip 不超过 **16MB**。发布前确认没有把 `__pycache__`、`data/`、`.git` 打进去：

```bash
zip -r astrbot_plugin_xilian_report.zip . \
  -x "*/__pycache__/*" "*.pyc" ".git/*" "data/*" "*.zip" "_render_tmp_*"
```

> 1.1.0 起运行时数据已迁出插件目录（存到 AstrBot 的 `plugin_data/`），
> 插件目录内不再产生缓存文件。

### AstrBot 4.28.1+ 的原地更新

AstrBot 4.28.1 及更高版本支持通过 WebUI 直接上传 zip 覆盖已安装的插件。上传前确保 `metadata.yaml` 的 `version` 已递增。

**4.28.0 及更早版本不支持**，需要先卸载旧插件，或直接用服务器脚本覆盖。

### 服务器上快速更新脚本

放在插件目录外（比如 `data/plugins/deploy_xilian.sh`），每次本地打包后 scp 上去，执行：

```bash
sudo bash deploy_xilian.sh /tmp/astrbot_plugin_xilian_report.zip
```

脚本会自动备份、解压、保留 `data/`、清缓存、重启进程。

---

## 许可

代码以 [MIT](LICENSE) 发布。参考 [Ubot/ubot-plugin-wwreport](https://github.com/UsotsukiKaze/Ubot)
的设计重写，未直接复制其代码。内置字体与第三方资源声明见
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。