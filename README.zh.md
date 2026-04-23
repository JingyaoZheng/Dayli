<div align="center">

# Dayli

<img src="assets/pet/cat_idle.gif" alt="猫" width="108" />
<img src="assets/pet/dog_idle.gif" alt="狗" width="108" />
<img src="assets/pet/bear_idle.gif" alt="熊" width="108" />

**坐在你桌面上的小助手，每天早上帮你回顾昨天、规划今天。**

[![English](https://img.shields.io/badge/lang-English-blue.svg)](README.md)
[![中文](https://img.shields.io/badge/lang-中文-red.svg)](README.zh.md)
![Python](https://img.shields.io/badge/python-3.10+-3776AB.svg?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows-0078D4.svg?logo=windows&logoColor=white)
![Claude Agent SDK](https://img.shields.io/badge/built%20on-Claude%20Agent%20SDK-D97757.svg)

</div>

---

Windows 桌面宠物。开机自启动，坐在透明无边框窗口里始终置顶；每天到点（默认 08:00）在气泡里说一句 *"你昨天做了什么 + 今天要做什么"*，点一下摸摸它，双击打开对话窗继续聊。

| | |
|---|---|
| **输出** | 本地 `logs\YYYY-MM-DD.md` · Notion 日志库 · 气泡 TL;DR。邮件默认关闭。 |
| **数据源** | GitHub · Zotero · Notion 未完成任务 · Notion 最近编辑 · 日历（今日）· Claude Code 本地 transcripts · ChatGPT 手动导出 · claude.ai 手动导出。 |
| **报告范围** | 回顾**昨天**，规划**今天**。 |
| **双语** | 界面 / prompt / 生成的日报都跟着 `PET_LANGUAGE=zh\|en` 切换。 |

---

## 先决条件

### 1. 创建 conda 环境

```powershell
conda create -n dayli python=3.10 -y
conda activate dayli
pip install -r requirements.txt
```

> 作者本机用 conda（`D:\anoconda3`）而非 venv；如果你用 venv / uv / poetry 一样能装，`requirements.txt` 就是全部依赖。

### 2. Claude Code CLI（SDK 运行时依赖）

```powershell
npm install -g @anthropic-ai/claude-code
```

验证：`claude --version`

### 3. 凭据准备（填入 `.env`）

复制 `.env.example` 到 `.env`，按下表填：

| 变量 | 获取位置 |
|---|---|
| `ANTHROPIC_API_KEY` | <https://console.anthropic.com/settings/keys>（或者用下面的代理方案） |
| `ANTHROPIC_BASE_URL` + `ANTHROPIC_AUTH_TOKEN` | 可选。用代理 / OpenRouter / 自建网关时填。**只写 host 根**（如 `https://openrouter.ai/api`），不要带 `/v1` —— CLI 自己会拼 `/v1/messages`，多写一层会 404 且提示为 "model not found"。|
| `GITHUB_TOKEN` | <https://github.com/settings/tokens> → classic，scopes: `repo`, `read:user` |
| `ZOTERO_USER_ID` + `ZOTERO_API_KEY` | <https://www.zotero.org/settings/keys> |
| `NOTION_TOKEN` | <https://www.notion.so/profile/integrations> 新建 internal integration |
| `NOTION_JOURNAL_DB_ID` / `NOTION_TASK_DB_ID` | Notion DB URL 中间那串 32 位；**DB 要在 Connections 里加上刚建的 integration** |
| 日历 | 见下方 "日历提供商" 一节（Google / Apple iCloud / Outlook stub / 无） |

### 4. Notion 数据库结构

**Journal DB**（`NOTION_JOURNAL_DB_ID`）：`Title` (title) · `Date` (date) · `Summary` (rich_text)

**Task DB**（`NOTION_TASK_DB_ID`）：`Name` (title) · `Status` (status/select: `Todo|In Progress|Done|Cancelled`) · `Due` (date, optional) · `Priority` (select: `High|Medium|Low`, optional)

列名不同时，在 `.env` 里改 `NOTION_*_PROP` 变量。

帮你建好 / 修好结构的脚本：

```powershell
python scripts\setup_notion.py            # 新建两个库 + 必要列（会把 DB ID 打印出来）
python scripts\repair_notion_schema.py    # 列缺了 / 改名漂移了就跑这个，幂等
python scripts\diagnose_notion.py         # 只读验证；加 --create 做一次端到端写入
```

> `notion-client` 3.x 移除了 `databases.query()`，内部改用 `data_sources.query()`；schema 改动也必须走 `data_sources.update`。这些已经在 `src/notion_helpers.py` 处理好了，跟 DB 直接打交道时注意就行。

### 5. 日历提供商（可选）

`.env` 里 `CALENDAR_PROVIDER` 选一个：

| 值 | 配置 | 备注 |
|---|---|---|
| `none` | 不用日历；今日计划那节不含日历事件 | 默认；先快速跑通用这个 |
| `google` | `GOOGLE_CLIENT_SECRETS_PATH` 指向 OAuth JSON；首次跑弹浏览器授权一次 | Google Cloud Console → Desktop OAuth client；启用 Calendar API |
| `apple` | `APPLE_ID` + `APPLE_APP_PASSWORD`（app-specific，不是 Apple ID 密码） | iPhone 默认日历就是这个；2FA 必开；去 <https://appleid.apple.com/account/manage> 生成 app-specific 密码 |
| `outlook` | **暂未实现** —— 需要 Azure AD 注册 + MS Graph | 想用告诉我 "add outlook for real"，注明你用个人 outlook.com 还是公司 M365 |

切换时只改 `CALENDAR_PROVIDER` 这一行，其他 provider 的 env 变量空着也不报错。

---

## 第一次跑

```powershell
conda activate dayli
cd <repo-path>

# (一次性) 首次 Google OAuth，弹浏览器授权 Calendar readonly
python -c "from src.gauth import get_service; get_service()"

# dry test：环境能不能加载
python -c "from src.config import load_config; load_config(); print('env ok')"

# 跑宠物
pythonw pet.py
```

看到的：桌面右下角出现一只小动物；气泡先说"早安～正在回顾你昨天做的事"。约 30–120 秒后气泡变成当日 TL;DR；`logs\<昨日>.md` 写入；Notion 日志库新增一页；托盘多了一个图标。

开发中需要频繁重启 pet 时**先 kill 旧进程**：`scripts\kill_pet.cmd`（单实例 mutex 会让新启动的 pythonw 静默退出）。

## 登录自启（上生产）

```cmd
scripts\install_startup.cmd
```

会在 `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\` 建一个 `Dayli.lnk`，下次开机自动跑。重启 Windows 验证，或直接 `pythonw pet.py`。

卸载：`scripts\uninstall_startup.cmd`。

---

## 日常使用

- **拖动宠物**：鼠标按住即可，位置存在 `state.json`。松开时如果靠近屏幕边缘会自动贴边 "半露头"。
- **单击宠物 = 摸摸**：宠物会抖一下 + 弹个随机反应气泡。
- **双击宠物 = 打开对话**：进入聊天窗，可问"昨天 GitHub 做了什么"之类。
- **点气泡**：打开对话窗并把气泡内容作为上下文。
- **托盘右键菜单**：
  - 显示 / 隐藏宠物
  - 打开对话
  - **查看最近日报** —— 列出本地 md + Notion 日志页（合集 + 来源标签），一行一个，View / Delete（合并的旧 "ReportsDialog"）
  - 在 Notion 打开（最近一页；空库 / API 错 / 未配置会给出不同提示）
  - 重新生成昨日总结（强制再跑一次早报流）
  - **设置…** —— 统一三标签：人格 · 报告风格 · API（见下）
  - 退出
- **紧急退出**：宠物 / 聊天窗右键 → 退出 · `Ctrl+Q` · 托盘右键退出 · 最后 `scripts\kill_pet.cmd`。

## 设置对话框

所有配置都在一个带三个 tab 的对话框里，底部一个**保存**按钮按顺序提交：

| Tab | 修改的文件 | 说明 |
|---|---|---|
| 人格 | `.env` 里的 `PET_NAME` + `prompts/persona[.lang].md` | 宠物名和语气，语气用 Markdown 直接写自然语言 |
| 报告风格 | `prompts/report_style.<lang>.md` | 你对报告措辞 / 重点 / 字数的偏好；注入到 greeting 的 `{user_style_guide}` 槽位。**不会**让你直接改 `greeting.md`（那里有正则硬依赖的 `<BUBBLE>/<MARKDOWN>` 封装） |
| API | `ANTHROPIC_BASE_URL` + API Key + 内嵌 "测试连接" | 测试按钮模拟 CLI 的 `/v1/messages` 路径，URL 末尾带 `/v1` 会自动被去掉 |

## 定制

- **换宠物形象**：默认带三种素材（`cat_idle.gif` · `dog_idle.gif` 彩色，`bear_idle.gif` 线稿），详见 `assets\pet\README.md`。通过 `.env` 的 `PET_SPRITE=` 切换或指向自己的 gif。
- **宠物大小**：`PET_SIZE=` 像素值（最小 64，默认 140）。窗口会自动按 `max(220, size+80) × size+140` 扩。
- **换宠物语气**：改 `prompts\persona.md`（中文）/ `prompts\persona.en.md`（英文）。保存即生效。
- **切换语言（中 / 英）**：`.env` 里 `PET_LANGUAGE=zh` 或 `en`。
  - 切了之后：托盘菜单、对话窗 UI、气泡问候、LLM 日报正文**都跟着换语言**。
  - `PET_NAME` 留空时默认随语言变（zh → `小助`，en → `Buddy`）。
  - Prompt loader 会优先找 `<name>.<lang>.md`，找不到再 fallback 到 `<name>.md`。
- **调每日问候触发时间**：`.env` 里 `PET_GREETING_TIME=HH:MM`（默认 `08:00`）。后台调度器每分钟检查：今日未生成 + 已过点 → 立即跑；还没到点 → 等到钟点；启动时已过点且今日未生成（典型"中午才第一次打开"）会立即补一次。
- **启用邮件**：`PET_ENABLE_EMAIL=true` + 填 Gmail App Password（账户需先开 2FA）。邮件后端走 `smtplib`，不走 Gmail API。
- **切换 LLM 服务商 / base URL**（例如走 OpenRouter / 自建网关）：`.env` 填 `ANTHROPIC_BASE_URL` + `ANTHROPIC_AUTH_TOKEN` + 改 `CLAUDE_MODEL`。**再次提醒：`ANTHROPIC_BASE_URL` 只写 host 根，别带 `/v1`**。

## ChatGPT / claude.ai 历史

这两个源**没有干净的自动方案**（没有稳定的官方 API，爬网页不靠谱），走手动导出：

1. ChatGPT：<https://chatgpt.com/#settings/DataControls> → Export data → 收到邮件下载 zip → 解压后把 `conversations.json` 丢进 `data\chatgpt\`
2. claude.ai：Settings → Export data → 同样导出 JSON → 丢进 `data\claude_ai\`
3. 宠物下次问候时会自动读这两个目录里最新的那份。

几天导一次都可以，没导出也不报错，只是那节会写"无新导出"。

## 故障排查

| 症状 | 看这里 |
|---|---|
| 宠物根本没出来 | 先 `tasklist /fi "imagename eq pythonw.exe"` 看是否已有进程；单实例 mutex 会让第二次启动静默退出。确认没残留再看 `logs\pet.log`。 |
| 气泡一直停在"正在回顾" | `logs\pet.log`；常见原因：Notion DB 没 share、API key 无效、网络问题 |
| 启动 pet 时闪一下 cmd 黑窗 | 已由 `gui/_win_hide_console.py` 给 SDK 子进程打上 `CREATE_NO_WINDOW`。如果升级 SDK 后又复现，很可能 SDK 换了 import 形式，看该模块的注释处理 |
| 聊天窗秒掉：exit code 3221225786 | 早报还在跑的时候你打开了聊天。`cli_lock` 已经加了 await 门；如果仍然命中，检查是不是在早报运行时点了"重新生成昨日总结"（已知并发缺口） |
| 日报 / 聊天稳定报 "model not found" | 99% 是 `ANTHROPIC_BASE_URL` 末尾多了 `/v1`。去掉重来 |
| 弹出对话框是深色主题 | 不该出现。发生了说明 `.PetWindow` QSS scoping 又退化成 `QWidget`，或者 `apply_light_palette(app)` 没在窗口构造前被调用 |
| 托盘没图标 | Windows 把图标隐藏了，任务栏右下角 "^" 箭头展开看 |
| 双启了 | 理论上不应该；命名内核 mutex（见 `gui/single_instance.py`）失效时检查 `logs\pet.log` |
| 宠物图糊了 | 素材尺寸太小；换成 ≥ 240×240 的 gif/png，或者改 `PET_SIZE=` 小一点 |

### 诊断脚本

`scripts/` 里一堆 `diagnose_*.py`，从简到繁：

- `diagnose_cli.py` —— 一次性跑 bundled `claude.exe`，验证连通
- `diagnose_chat.py` —— 脱离 qasync 跑一次 ChatWindow
- `diagnose_concurrent.py` —— 两路并发 `query()`
- `diagnose_qasync.py` —— 同上，在 Qt 事件循环下
- `diagnose_3way.py` —— 三路 SDK（bootstrap + regenerate + chat）
- `diagnose_notion.py` —— Notion 读写自检
- `grab_dialog_screenshots.py` —— 把所有对话框截图到 `logs/ui_snapshots/`（对话框会挂在 PetWindow 下，这样能重现 QSS 级联问题）

## 目录速查

```
pet.py                            主入口；起 greeting 调度 + GUI
src\
  config.py gauth.py server.py
  tools_fetch.py tools_write.py   # @tool 函数，注册到 MCP "daily" server
  tools_chat_history.py           # Claude Code / ChatGPT / claude.ai 导出扫描
  notion_helpers.py               # data_source_id 缓存
  calendar_providers\             # google / apple / outlook / none
gui\
  pet_window.py animated_sprite.py speech_bubble.py chat_window.py
  summary_flow.py state.py single_instance.py tray.py menu.py
  i18n.py claude_options.py theme.py
  settings_dialog.py persona_editor.py report_prompt_editor.py   # 统一设置弹窗 + 各 tab 页
  reports.py reports_dialog.py                                   # 查看 + 删除 合并
  busy_indicator.py cli_lock.py
  _win_dwm.py _win_hide_console.py                               # Windows 专属补丁
prompts\
  system.md greeting.md chat_preamble.md persona.md report_style.zh.md
  + *.en.md
assets\pet\
  cat_idle.gif dog_idle.gif bear_idle.gif pet_idle.png
  tray_icon.png cat_tray_icon.png bear_tray_icon.png
data\{chatgpt,claude_ai}\          # 你手动导出的 JSON 放这
scripts\                           # 安装启动项、素材生成、诊断、Notion 初始化 / 修复
logs\                              # 日常 markdown + pet.log + ui_snapshots\
state.json                         # last_greeted_date + 窗口位置
```
