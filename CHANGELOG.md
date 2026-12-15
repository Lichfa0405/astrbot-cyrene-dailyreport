# 更新日志

## [1.2.1] - 2026-12-16

### 修复

- 移除 `db.py` 模块级在插件目录内创建 `data/` 的回退逻辑：持久化数据统一保存到
  `data/plugin_data/astrbot_plugin_xilian_report/`，`init_db()` 的 `data_dir` 改为必填，
  未初始化即调用数据库操作会明确报错，杜绝任何数据写入插件自身目录

## [1.2.0] - 2026-12-14

### 修复

- 修复日期卡「星期X」竖排挤压、日期溢出边框的问题：日期卡改为弹性纵向布局，
  星期字号 35px→26px 并禁止换行，日期胶囊固定宽度居中，整体不再依赖绝对定位

### 新增（可自定义方向）

- **自定义 CSS 覆盖**：WebUI 插件配置新增 `custom_css`（代码编辑器控件），
  追加在日报样式之后，可覆盖任意样式（背景色、字号、圆角、板块显隐等），
  无需改代码、无需懂前端也能微调
- **自定义头像**：`custom_avatar` 支持 WebUI 上传图片或填图片 URL，
  替换左上角昔涟立绘；留空回退内置立绘
- **自定义背景图**：`custom_bg_image` 支持上传图片或 URL，替换默认粉色背景
- 模板 `main.html` 注入 `data.custom_css` / `data.bg_image` / `data.avatar`，
  图片地址支持 file 控件路径列表、URL、本地路径三种填法

## [1.1.1] - 2026-12-14

### 修复

- 修复 1.1.0 替换标题字体后，日报顶部标题「昔涟日报」变大、竖排并与副标题/日期卡重叠的问题：
  标题区由绝对定位悬伸改为常规流式布局（flex 纵向），字号调整为 Noto Sans SC 可容纳的尺寸，
  经 Chromium 实测标题单行显示、零溢出、零重叠。

## [1.1.0] - 2026-12-14

### 修复

- 修复非 OneBot 平台（NapCat/QQ官方等）推送时 UMO 前缀硬编码 `aiocqhttp` 导致发送失败的问题：现在自动探测当前平台实例前缀
- 修复 `cmd_status` 在无参数时报错（IndexError）的问题：现在显示当前群推送状态，并支持在群内直接开关本群推送
- 修复数据库、缓存写在插件自身目录导致插件更新/重装时数据丢失的问题：迁移到 `data/plugin_data/astrbot_plugin_xilian_report/`
- 修复 `render.py` 中遗留调试代码（`logger.error`、`if False` 死分支）与并发渲染临时文件互相覆盖的问题
- 修复 playwright 启动参数 `channel="chromium"` 在部分环境找不到浏览器的问题；渲染失败现在会记录完整异常
- 修复 60S 板块 alapi 分支错误时返回空列表、不再回退公共接口的问题
- 修复节日倒计时依赖 `chinesecalendar` 库（对新一年数据支持滞后、接口不稳定）的问题：清明节改为固定公历日期，农历转换全部加兜底
- 修复 `get_lunar_date_str` 在 zhdate 异常时崩溃的问题：增加 lunardate 兜底
- 修复星期显示只有单字的问题（如「一」→「星期一」）
- 移除未使用的导入和死代码（`models.SixDataTo` 保留、`db.set_last_sender` 等）

### 合规（插件市场发布要求）

- `metadata.yaml`：修正 `author`（原为占位符「你的名字」）、`repo`（原为占位符地址），补充 `short_desc`、`category`、`tags`、`astrbot_version`，`version` 加引号
- 移除商用需授权的「上首方糖体 SSFangTangTi」字体，标题字体改用 Noto Sans SC Bold（SIL OFL 1.1）
- Noto Sans SC 字体子集化（8.4MB+8.1MB → 约 170KB×2），图片资源压缩，整体体积满足插件市场 16MB 限制
- 新增 `LICENSE`（MIT）、`THIRD_PARTY_NOTICES.md`、`logo.png`（256×256）、`.gitignore`
- `requirements.txt` 精简：移除 AstrBot 已自带的 httpx / pydantic / jinja2 / playwright / chinesecalendar

## [1.0.1] - 2026-09-24

### 新增

- 定时推送到指定群
- 平台实例 ID 配置，支持 NapCat / QQ官方 / 微信
- `push_groups` 支持纯群号和完整 UMO 两种填法
- README 完整文档

### 优化

- 渲染改用元素裁剪，消除底部白底
- 副标题字号缩小，半栏区高度按内容撑开，全宽卡片间距收紧
- 精简 `requirements.txt`，移除 AstrBot 已自带的依赖

### 修复

- 板块数据键 `items` 与 Jinja2 内置方法冲突
- 缓存命中导致新代码不生效
- 硬编码 `aiocqhttp` 前缀导致 NapCat 推送失败（1.1.0 彻底修复：改为自动探测）

## [1.0.0] - 2026-09-17

首个可用版本，参考 Ubot/ubot-plugin-wwreport 重写。
