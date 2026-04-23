<div align="center">

# Dayli

<img src="assets/pet/cat_idle.gif" alt="cat" width="108" />
<img src="assets/pet/dog_idle.gif" alt="dog" width="108" />
<img src="assets/pet/bear_idle.gif" alt="bear" width="108" />

**Your desktop pet that reads your day back to you.**

[![English](https://img.shields.io/badge/lang-English-blue.svg)](README.md)
[![中文](https://img.shields.io/badge/lang-中文-red.svg)](README.zh.md)
![Python](https://img.shields.io/badge/python-3.10+-3776AB.svg?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows-0078D4.svg?logo=windows&logoColor=white)
![Claude Agent SDK](https://img.shields.io/badge/built%20on-Claude%20Agent%20SDK-D97757.svg)

</div>

---

A Windows desktop pet that auto-starts at login and lives in a frameless always-on-top transparent window. At a configured time each day (default 08:00) it speaks a short TL;DR bubble — *"here's what you did yesterday + what to do today"* — and writes the full report to disk. Click to pat, double-click to open a chat window and ask follow-up questions.

| | |
|---|---|
| **Outputs** | Local `logs/YYYY-MM-DD.md` · Notion journal page · TL;DR bubble. Email is opt-in. |
| **Data sources** | GitHub · Zotero · Notion unfinished tasks · Notion recent edits · today's calendar · Claude Code local transcripts · ChatGPT manual export · claude.ai manual export. |
| **Report scope** | Recap **yesterday**, plan **today**. |
| **Languages** | UI, prompts, and generated report all switch on `PET_LANGUAGE=zh\|en`. |

---

## Prerequisites

### 1. Create the conda env

```powershell
conda create -n dayli python=3.10 -y
conda activate dayli
pip install -r requirements.txt
```

> The author uses conda (`D:\anoconda3`) rather than venv — venv / uv / poetry work fine too; `requirements.txt` is the whole dependency list.

### 2. Claude Code CLI (runtime dependency of the SDK)

```powershell
npm install -g @anthropic-ai/claude-code
```

Verify: `claude --version`

### 3. Credentials (`.env`)

Copy `.env.example` to `.env` and fill in:

| Variable | Where to get it |
|---|---|
| `ANTHROPIC_API_KEY` | <https://console.anthropic.com/settings/keys> (or use a proxy — see next row) |
| `ANTHROPIC_BASE_URL` + `ANTHROPIC_AUTH_TOKEN` | Optional. Point at a proxy / OpenRouter / self-hosted gateway. **Host root only** (e.g. `https://openrouter.ai/api`), no trailing `/v1` — the CLI appends `/v1/messages` itself; a trailing `/v1` yields 404s that surface as bogus "model not found" errors. |
| `GITHUB_TOKEN` | <https://github.com/settings/tokens> → classic, scopes: `repo`, `read:user` |
| `ZOTERO_USER_ID` + `ZOTERO_API_KEY` | <https://www.zotero.org/settings/keys> |
| `NOTION_TOKEN` | <https://www.notion.so/profile/integrations>, create an internal integration |
| `NOTION_JOURNAL_DB_ID` / `NOTION_TASK_DB_ID` | The 32-char slug in the Notion DB URL. **Don't forget to add the integration under each DB's Connections menu** |
| Calendar | See "Calendar providers" below (Google / Apple iCloud / Outlook stub / none) |

### 4. Notion database schema

**Journal DB** (`NOTION_JOURNAL_DB_ID`): `Title` (title) · `Date` (date) · `Summary` (rich_text)

**Task DB** (`NOTION_TASK_DB_ID`): `Name` (title) · `Status` (status/select: `Todo|In Progress|Done|Cancelled`) · `Due` (date, optional) · `Priority` (select: `High|Medium|Low`, optional)

If your column names differ, override `NOTION_*_PROP` in `.env`.

Helper scripts for creating / repairing the schema:

```powershell
python scripts\setup_notion.py            # creates both DBs with required columns; prints the DB IDs
python scripts\repair_notion_schema.py    # idempotent repair if columns drifted / got renamed
python scripts\diagnose_notion.py         # read-only self-check; add --create for an end-to-end write
```

> `notion-client` 3.x removed `databases.query()` — the code uses `data_sources.query()` internally, and schema mutations go through `data_sources.update`. `src/notion_helpers.py` handles this; just be aware if you hit the DBs directly.

### 5. Calendar providers (optional)

Pick one in `.env`:

| `CALENDAR_PROVIDER` | Setup | Notes |
|---|---|---|
| `none` | Nothing — today's-events section just omits calendar | Default; use this to smoke-test the rest first |
| `google` | `GOOGLE_CLIENT_SECRETS_PATH` → OAuth JSON; first run opens a browser to authorise | Google Cloud Console → Desktop OAuth client; enable the Calendar API |
| `apple` | `APPLE_ID` + `APPLE_APP_PASSWORD` (app-specific, NOT your Apple ID password) | iPhone's default calendar. 2FA must be on; generate an app-specific password at <https://appleid.apple.com/account/manage> |
| `outlook` | **Not implemented yet** — needs Azure AD + MS Graph | Open an issue / ping me if you actually want this |

Switching providers only touches that one line — unused providers' env vars can stay blank.

---

## First run

```powershell
conda activate dayli
cd <repo-path>

# (one-time) Google OAuth: pops the browser for read-only Calendar scope
python -c "from src.gauth import get_service; get_service()"

# dry test: does the env load?
python -c "from src.config import load_config; load_config(); print('env ok')"

# run the pet
pythonw pet.py
```

What you should see: a small animal appears in the bottom-right of the screen; the bubble says "Morning — reviewing what you did yesterday". About 30–120s later the bubble turns into today's TL;DR; `logs/<yesterday>.md` is written; a new page appears in the Notion journal DB; a tray icon shows up.

When iterating during development, **kill the old pythonw first**: `scripts\kill_pet.cmd` — the single-instance mutex will otherwise silently exit the new launch.

## Launch at login (production)

```cmd
scripts\install_startup.cmd
```

Drops a `Dayli.lnk` in `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\`. Reboot to verify, or just run `pythonw pet.py`.

Uninstall: `scripts\uninstall_startup.cmd`.

---

## Daily use

- **Drag the pet**: press-hold and move; position is persisted to `state.json`. Release near a screen edge and it snaps half off-screen.
- **Single-click = pat**: pet bounces, shows a random reaction bubble.
- **Double-click = open chat**: ask things like "what did I push to GitHub yesterday?"
- **Click the bubble**: opens chat with the bubble content as context.
- **Tray right-click menu**:
  - Show / hide pet
  - Open chat
  - **View recent reports** — lists local `md` + Notion journal pages (union, source-tagged); per-row View / Delete (the old split "view" and "delete" dialogs are now merged)
  - Open latest in Notion (separate reason codes for empty / API error / not configured)
  - Regenerate yesterday's summary (re-runs the morning flow)
  - **Settings…** — one unified dialog with three tabs: Persona · Report style · API (see below)
  - Quit
- **Emergency quit**: right-click pet → Quit · `Ctrl+Q` · tray right-click → Quit · last resort `scripts\kill_pet.cmd`.

## Settings dialog

Everything configurable lives in one three-tab dialog with a single Save button at the bottom (tabs save in order; the first failure switches to that tab):

| Tab | Edits | Notes |
|---|---|---|
| Persona | `PET_NAME` in `.env` + `prompts/persona[.lang].md` | Pet name and tone; the persona body is free-form Markdown |
| Report style | `prompts/report_style.<lang>.md` | Your preferences about tone / focus / length, injected into the daily prompt via the `{user_style_guide}` slot. Deliberately **doesn't** let you edit `greeting.md` directly — that file has regex-hard dependencies on the `<BUBBLE>/<MARKDOWN>` envelope |
| API | `ANTHROPIC_BASE_URL` + API key + inline "Test connection" | The test button mimics the CLI's `/v1/messages` path; a trailing `/v1` in the URL is stripped automatically on save |

## Customisation

- **Change the sprite**: three GIFs ship by default (`cat_idle.gif` · `dog_idle.gif` coloured, `bear_idle.gif` line-art). See `assets/pet/README.md`. Swap via `.env`'s `PET_SPRITE=`, or point it at your own gif.
- **Pet size**: `PET_SIZE=` in pixels (min 64, default 140). The window auto-resizes to `max(220, size+80) × size+140`.
- **Change the tone**: edit `prompts/persona.md` (zh) or `prompts/persona.en.md` (en). Hot-reloaded.
- **Switch language (zh / en)**: `PET_LANGUAGE=zh|en` in `.env`. Flips the tray menu, chat UI, greeting bubble, and the LLM's report language together. When `PET_NAME` is empty, the default follows language (`zh → 小助`, `en → Buddy`). The prompt loader tries `<name>.<lang>.md` first and falls back to `<name>.md`.
- **Change the daily trigger time**: `PET_GREETING_TIME=HH:MM` in `.env` (default `08:00`). A background scheduler polls every 60s: if today's greeting hasn't fired and the target has passed, it runs immediately — otherwise it waits. If you launch the pet after the target on a fresh day (the "first opened it at noon" case) it catches up on the spot.
- **Enable email**: `PET_ENABLE_EMAIL=true` + Gmail App Password (2FA must be on for the account). Delivery goes through `smtplib`, not the Gmail API.
- **Switch LLM provider / base URL** (e.g. OpenRouter or a self-hosted gateway): set `ANTHROPIC_BASE_URL` + `ANTHROPIC_AUTH_TOKEN` + `CLAUDE_MODEL`. **Reminder: host root only; no trailing `/v1`.**

## ChatGPT / claude.ai history

These two sources have **no clean automation path** (no stable public API, scrapers break). Manual export:

1. ChatGPT: <https://chatgpt.com/#settings/DataControls> → Export data → download the zip from your inbox → unzip → drop `conversations.json` into `data/chatgpt/`
2. claude.ai: Settings → Export data → drop the JSON into `data/claude_ai/`
3. The pet auto-reads the most recent file in each directory on its next run.

A cadence of "once every few days" works fine. No file = that section just says "no new export" — it doesn't error.

## Troubleshooting

| Symptom | Where to look |
|---|---|
| Pet doesn't appear | Run `tasklist /fi "imagename eq pythonw.exe"` first — the single-instance mutex makes a second launch exit silently. If no process is running, check `logs\pet.log`. |
| Bubble stuck on "reviewing…" | `logs\pet.log`. Usual causes: Notion DB not shared with the integration, bad API key, network |
| Black cmd window flashes on launch | Already patched (`gui/_win_hide_console.py` adds `CREATE_NO_WINDOW` to SDK subprocesses). If it comes back after an SDK upgrade, the SDK probably switched its import form — see the comment in that file |
| Chat dies instantly with exit code 3221225786 | The greeting was still streaming when you opened chat. The `cli_lock` gate should prevent it; if it still trips, check whether you hit "Regenerate" while the chat window was already open (known concurrency gap) |
| Every generation fails with "model not found" | 99% of the time: `ANTHROPIC_BASE_URL` has a trailing `/v1`. Remove it. |
| Dialogs render in dark theme | Shouldn't happen. If it does, the `.PetWindow` QSS scope regressed to `QWidget`, or `apply_light_palette(app)` wasn't called before a widget was constructed |
| Tray icon missing | Windows collapsed it into the overflow tray — click the `^` next to the clock |
| Multiple instances running | Shouldn't happen — the named kernel mutex blocks this. If it did, check `logs\pet.log` |
| Sprite looks blurry | Source asset too small; use ≥ 240×240 gif/png, or set `PET_SIZE=` smaller |

### Diagnostic scripts

A progressive ladder in `scripts/`:

- `diagnose_cli.py` — one-shot run of the bundled `claude.exe` to check connectivity
- `diagnose_chat.py` — ChatWindow setup outside the qasync loop
- `diagnose_concurrent.py` — two parallel `query()` calls
- `diagnose_qasync.py` — same, under Qt's event loop
- `diagnose_3way.py` — three parallel SDK flows (bootstrap + regenerate + chat)
- `diagnose_notion.py` — Notion auth / read / write self-check
- `grab_dialog_screenshots.py` — renders every dialog (parented to a PetWindow, which is required to reproduce QSS-cascade bugs) and saves PNGs to `logs/ui_snapshots/`

## Project layout

```
pet.py                            entry point; starts greeting scheduler + GUI
src/
  config.py gauth.py server.py
  tools_fetch.py tools_write.py   # @tool functions registered on the "daily" MCP server
  tools_chat_history.py           # Claude Code / ChatGPT / claude.ai export scanners
  notion_helpers.py               # caches data_source_id
  calendar_providers/             # google / apple / outlook / none
gui/
  pet_window.py animated_sprite.py speech_bubble.py chat_window.py
  summary_flow.py state.py single_instance.py tray.py menu.py
  i18n.py claude_options.py theme.py
  settings_dialog.py persona_editor.py report_prompt_editor.py   # unified settings dialog + per-tab pages
  reports.py reports_dialog.py                                   # merged view + delete flow
  busy_indicator.py cli_lock.py
  _win_dwm.py _win_hide_console.py                               # Windows-only shims
prompts/
  system.md greeting.md chat_preamble.md persona.md report_style.zh.md
  + *.en.md siblings
assets/pet/
  cat_idle.gif dog_idle.gif bear_idle.gif pet_idle.png
  tray_icon.png cat_tray_icon.png bear_tray_icon.png
data/{chatgpt,claude_ai}/          # drop your manual JSON exports here
scripts/                           # startup shortcut, sprite generator, diagnostics, Notion setup/repair
logs/                              # daily markdown + pet.log + ui_snapshots/
state.json                         # last_greeted_date + window position
```
