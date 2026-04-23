"""UI string table + language-specific prompt loader.

Two functions:

* ``t(lang, key, **fmt)`` — look up a UI string in the chosen language. Falls back
  to Chinese if the key is missing in the target language, then to the raw key.
* ``read_lang_prompt(cfg, name)`` — read ``prompts/<name>.<lang>.md`` if it exists,
  else fall back to ``prompts/<name>.md``. Keeps existing Chinese files working
  as the implicit fallback without renaming them.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.config import Config


STRINGS: dict[str, dict[str, str]] = {
    "zh": {
        "greeting_in_progress": "{greeting_word}～正在回顾你昨天做的事…（{date}）",
        "greeting_failed": "昨日总结没生成出来（{error}），点我重试。",
        "busy_starting": "正在生成昨日报告…",
        "busy_step": "{step}. {label}…",
        "busy_composing": "整理成文中…",
        "greeting_summary_note": "今日问候已生成，摘要见下：",
        "greeting_status_done": "✓  今日日报已生成",
        "greeting_status_pending": "⏳  等待调度器触发…",
        "greeting_status_scheduled": "⏰  下次触发: 今日 {time}",
        "tray_toggle_pet": "👁  显示/隐藏宠物",
        "tray_open_chat": "💬  打开对话",
        "tray_view_latest": "📋  查看日报",
        "tray_open_in_notion": "🔗  在 Notion 打开",
        "tray_regenerate": "🔄  重新生成日报",
        "tray_unified_settings": "⚙  设置…",
        "reports_dialog_title": "日报",
        "reports_dialog_subtitle": "选一条日报：点「查看」在对话窗口读内容，点「删除」同时移除本地 md 和 Notion 页面（Notion 走 archive，30 天内可从回收站恢复）。",
        "reports_dialog_badge_local": "本地",
        "reports_dialog_badge_notion": "Notion",
        "reports_dialog_view": "查看",
        "reports_dialog_delete": "删除",
        "reports_dialog_close": "关闭",
        "reports_dialog_delete_confirm": "确定删除 {date} 的日报？本地 md 会被永久删掉（系统回收站除外），Notion 页面会归档到回收站。",
        "reports_dialog_empty": "（目前还没有任何日报）",
        "reports_dialog_empty_title": "还没有日报",
        "reports_dialog_empty_hint": "到了设定的生成时间（默认 08:00）会自动生成一份；你也可以右键托盘选择「重新生成日报」手动触发。",
        "reports_dialog_no_tldr": "（没提取到 TL;DR）",
        "reports_dialog_local_ok": "本地已删",
        "reports_dialog_local_fail": "本地删除失败（查 logs/pet.log）",
        "reports_dialog_notion_ok": "Notion 已归档",
        "reports_dialog_notion_fail": "Notion 归档失败",
        "reports_dialog_nothing": "这个日期没有可删的内容",
        "reports_dialog_view_local_missing": "{date} 只存在于 Notion，没有本地 md 可在对话里展示。点「在 Notion 打开」吧。",
        "settings_unified_title": "设置",
        "tab_persona": "人格",
        "tab_report_style": "报告风格",
        "tab_api": "API",
        "tray_quit": "⏻  退出",
        "chat_viewing_report": "——以下是已生成的 {date} 日报——",
        "report_notion_empty": "Notion 里还没有日报条目 —— 很可能早上同步失败了。从菜单点一次「重新生成昨日总结」就会写上去。",
        "report_notion_api_error": "Notion API 暂时连不上（网络问题、授权过期、或 schema 不匹配）。查 logs/pet.log 看具体错误，或稍后再试。",
        "report_notion_unconfigured": "还没配置 Notion —— .env 里缺 NOTION_TOKEN 或 NOTION_JOURNAL_DB_ID。",
        "tray_tooltip": "{pet_name} · 桌面助理",
        "chat_title": "{pet_name} · 对话",
        "chat_placeholder": "问点什么… (Enter 发送)",
        "chat_send": "发送",
        "chat_you": "你",
        "chat_tool_line_prefix": "[tool]",
        "chat_error_prefix": "[错误]",
        "chat_connect_failed": "连接失败：{error}",
        "chat_waiting_for_greeting": "早报生成中，稍等几秒再开始对话…",
        "settings_title": "API 设置",
        "settings_subtitle": "配置 Claude API 的端点和密钥。保存后会写入 .env，并立即生效于新的对话会话。",
        "settings_base_url": "Base URL",
        "settings_api_key": "API Key",
        "settings_base_url_hint": "留空 = 官方 api.anthropic.com。自定义代理请只填根 URL，末尾的 /v1 会自动去掉。",
        "settings_show_key": "显示 Key",
        "settings_test": "测试连接",
        "settings_testing": "正在连接…",
        "settings_test_ok": "连接成功",
        "settings_test_err": "连接失败",
        "settings_key_missing": "请先填入 API Key",
        "settings_saved_title": "已保存",
        "settings_saved_msg": "设置已写入 .env。已更新当前进程环境变量；新的对话会话会使用新配置，未生效的功能请重启宠物。",
        "cost_line": "本轮花费 ${cost:.4f} · {input_tok}→{output_tok} tok · {seconds:.1f}s",
        "cost_unavailable": "本轮费用未上报",
        "persona_title": "宠物人格与名字",
        "persona_subtitle": "给宠物起个名字，调它的说话风格。保存后下一轮对话就会生效，无需重启。",
        "persona_name_label": "名字",
        "persona_name_placeholder": "例如：小助、Buddy、瓜瓜…",
        "persona_name_hint": "对话里宠物的自称、气泡里的署名都会用这个名字。",
        "persona_body_label": "人格描述",
        "persona_hint": "编辑 {path}。文本里可以用 {{pet_name}} 占位符，它会在运行时被上面填的名字替换。",
        "persona_name_empty": "名字不能为空。",
        "persona_reset": "恢复默认",
        "persona_reset_confirm": "恢复默认会覆盖编辑区里的文本（还没写盘）—— 点 Cancel 即可作废。继续？",
        "persona_empty": "人格文本不能为空。",
        "report_prompt_title": "日报风格自定义",
        "report_prompt_subtitle": "写一段你对日报格式 / 用词 / 详略的偏好，会作为最高优先级指令注入到每日总结的提示词里。留空 = 使用默认结构。",
        "report_prompt_hint": "保存位置：prompts/{path}。内容作为 addendum 注入 greeting.md，不会影响工具调用流程或 BUBBLE/MARKDOWN 解析。",
        "report_prompt_placeholder": "例如：每节只要 3 条、代码章节优先列 PR 合并数、一句话总结以数字开头…",
        "report_prompt_example": "载入示例",
        "report_prompt_clear": "清空",
        "report_prompt_clear_confirm": "清空会把编辑区里的文字全删掉（还没写盘）—— 点 Cancel 即可作废。继续？",
        "schedule_time_label": "每日触发时间",
        "schedule_time_hint": "每天到这个时间（本地时间）自动生成日报。若启动时今日尚未生成且已过设定时间，会立即补跑一次。改动保存后生效，无需重启。",
        "import_success_claude": "✓  已导入 {count} 条 Claude 对话",
        "import_success_openai": "✓  已导入 {count} 条 ChatGPT 对话",
        "import_success_claude_regen": "✓  已导入 {count} 条 Claude 对话 · 正在刷新日报…",
        "import_success_openai_regen": "✓  已导入 {count} 条 ChatGPT 对话 · 正在刷新日报…",
        "import_error_not_zip": "这不是 .zip 文件",
        "import_error_no_conversations": "zip 里没找到 conversations.json",
        "import_error_malformed": "conversations.json 解析失败",
        "import_error_read_failed": "zip 读不出来，详情看 logs/pet.log",
        "import_error_unknown_schema": "无法识别导出格式（不是 Claude/ChatGPT 标准导出？）",
    },
    "en": {
        "greeting_in_progress": "{greeting_word} — reviewing what you did on {date}…",
        "greeting_failed": "Couldn't generate yesterday's summary ({error}). Click me to retry.",
        "busy_starting": "Generating yesterday's report…",
        "busy_step": "{step}. {label}…",
        "busy_composing": "Composing the write-up…",
        "greeting_summary_note": "Summary generated. Details below:",
        "greeting_status_done": "✓  Today's report is generated",
        "greeting_status_pending": "⏳  Waiting for scheduler to fire…",
        "greeting_status_scheduled": "⏰  Next run: today {time}",
        "tray_toggle_pet": "👁  Show / Hide pet",
        "tray_open_chat": "💬  Open chat",
        "tray_view_latest": "📋  View reports",
        "tray_open_in_notion": "🔗  Open in Notion",
        "tray_regenerate": "🔄  Regenerate daily report",
        "tray_unified_settings": "⚙  Settings…",
        "reports_dialog_title": "Daily reports",
        "reports_dialog_subtitle": "Pick a report: View opens it in the chat window; Delete removes both the local markdown and the Notion page (Notion goes via archive — recoverable for 30 days).",
        "reports_dialog_badge_local": "local",
        "reports_dialog_badge_notion": "Notion",
        "reports_dialog_view": "View",
        "reports_dialog_delete": "Delete",
        "reports_dialog_close": "Close",
        "reports_dialog_delete_confirm": "Delete the {date} report? The local markdown is permanently removed (outside OS recycle-bin); the Notion page is archived and recoverable for 30 days.",
        "reports_dialog_empty": "(no reports yet)",
        "reports_dialog_empty_title": "No reports yet",
        "reports_dialog_empty_hint": "One will be generated automatically at your configured time (default 08:00). You can also right-click the tray and pick \"Regenerate\" to trigger one manually.",
        "reports_dialog_no_tldr": "(no TL;DR found)",
        "reports_dialog_local_ok": "local removed",
        "reports_dialog_local_fail": "local delete failed (see logs/pet.log)",
        "reports_dialog_notion_ok": "Notion archived",
        "reports_dialog_notion_fail": "Notion archive failed",
        "reports_dialog_nothing": "nothing to delete for that date",
        "reports_dialog_view_local_missing": "{date} only exists in Notion, no local markdown to show in chat. Use \"Open in Notion\" instead.",
        "settings_unified_title": "Settings",
        "tab_persona": "Persona",
        "tab_report_style": "Report style",
        "tab_api": "API",
        "tray_quit": "⏻  Quit",
        "chat_viewing_report": "— Viewing the generated report for {date} —",
        "report_notion_empty": "No journal entries in Notion yet — the morning sync likely failed. Run \"Regenerate yesterday's summary\" from the menu and the entry will land.",
        "report_notion_api_error": "Notion API is unreachable (network, auth, or schema mismatch). Check logs/pet.log for the exact error, or try again shortly.",
        "report_notion_unconfigured": "Notion isn't configured — .env is missing NOTION_TOKEN or NOTION_JOURNAL_DB_ID.",
        "tray_tooltip": "{pet_name} · Desktop assistant",
        "chat_title": "{pet_name} · Chat",
        "chat_placeholder": "Ask something… (Enter to send)",
        "chat_send": "Send",
        "chat_you": "You",
        "chat_tool_line_prefix": "[tool]",
        "chat_error_prefix": "[error]",
        "chat_connect_failed": "Connection failed: {error}",
        "chat_waiting_for_greeting": "Morning summary is generating, chat will start in a few seconds…",
        "settings_title": "API Settings",
        "settings_subtitle": "Configure your Claude endpoint and API key. Saved settings write to .env and apply to new chat sessions immediately.",
        "settings_base_url": "Base URL",
        "settings_api_key": "API Key",
        "settings_base_url_hint": "Empty = official api.anthropic.com. For proxies, use the host root only; a trailing /v1 is stripped automatically.",
        "settings_show_key": "Show key",
        "settings_test": "Test connection",
        "settings_testing": "Connecting…",
        "settings_test_ok": "Connected",
        "settings_test_err": "Connection failed",
        "settings_key_missing": "Please enter an API key first",
        "settings_saved_title": "Saved",
        "settings_saved_msg": "Settings written to .env and applied to the current process. New chat sessions will use the updated config; restart the pet for other features to pick them up.",
        "cost_line": "turn cost ${cost:.4f} · {input_tok}→{output_tok} tok · {seconds:.1f}s",
        "cost_unavailable": "turn cost not reported",
        "persona_title": "Pet name & persona",
        "persona_subtitle": "Give the pet a name and shape its voice. Saves apply on the next turn — no restart needed.",
        "persona_name_label": "Name",
        "persona_name_placeholder": "e.g. Buddy, Mochi, Helper…",
        "persona_name_hint": "The pet uses this name in chat, the bubble byline, and the tray tooltip.",
        "persona_body_label": "Persona prompt",
        "persona_hint": "Editing {path}. You may use {{pet_name}} as a placeholder — it will be replaced with the name above at runtime.",
        "persona_name_empty": "Name cannot be empty.",
        "persona_reset": "Reset to default",
        "persona_reset_confirm": "Reset will overwrite the editor contents (not the file yet). Cancel the dialog if you change your mind. Continue?",
        "persona_empty": "Persona text cannot be empty.",
        "report_prompt_title": "Daily report style",
        "report_prompt_subtitle": "Describe your format / tone / detail preferences for the daily summary. It will be injected into the greeting prompt as the highest-priority instruction. Leave blank to keep the default structure.",
        "report_prompt_hint": "Saved to prompts/{path}. Treated as an addendum to greeting.md; won't affect tool-use wiring or the BUBBLE/MARKDOWN parse contract.",
        "report_prompt_placeholder": "e.g. keep each section ≤3 bullets, lead the code section with PR merge count, TL;DR must start with a number…",
        "report_prompt_example": "Load example",
        "report_prompt_clear": "Clear",
        "report_prompt_clear_confirm": "Clear will wipe the editor contents (not the file yet). Cancel the dialog to back out. Continue?",
        "schedule_time_label": "Daily run time",
        "schedule_time_hint": "The daily report fires at this local time. If the pet launches after the set time on a day that hasn't been reported yet, it runs immediately. Changes take effect on save — no restart needed.",
        "import_success_claude": "✓  Imported {count} Claude conversations",
        "import_success_openai": "✓  Imported {count} ChatGPT conversations",
        "import_success_claude_regen": "✓  Imported {count} Claude conversations · refreshing daily report…",
        "import_success_openai_regen": "✓  Imported {count} ChatGPT conversations · refreshing daily report…",
        "import_error_not_zip": "Not a .zip file",
        "import_error_no_conversations": "No conversations.json inside the zip",
        "import_error_malformed": "conversations.json couldn't be parsed",
        "import_error_read_failed": "Couldn't read the zip — see logs/pet.log",
        "import_error_unknown_schema": "Unrecognised export format (not a standard Claude / ChatGPT export?)",
    },
}


def t(lang: str, key: str, **fmt) -> str:
    table = STRINGS.get(lang) or STRINGS["zh"]
    tmpl = table.get(key) or STRINGS["zh"].get(key) or key
    if not fmt:
        return tmpl
    try:
        return tmpl.format(**fmt)
    except (KeyError, IndexError):
        return tmpl


def pat_reactions(lang: str) -> list[str]:
    """Short, cute reactions shown in the speech bubble when the user pats
    the pet (single-click on the body). Kept small and random so repeated
    pats feel varied without being exhausting."""
    if lang == "en":
        return ["purr~", "hmm?", "(˘³˘)", "💕", "rrawr", "*pokes back*", "zzz", "hi"]
    return ["喵~", "嗯？", "摸摸~", "(=^･ω･^=)", "💕", "嗷呜", "哼哼", "蹭蹭"]


def time_greeting(lang: str, hour: int) -> str:
    """Return a period-appropriate greeting word for ``hour`` (0–23).

    Chinese buckets: 5–10 早安 · 11–13 中午好 · 14–17 下午好 · 18–22 晚上好 · else 夜深了.
    English buckets collapse to morning/noon/afternoon/evening/late.
    """
    if 5 <= hour <= 10:
        bucket = "morning"
    elif 11 <= hour <= 13:
        bucket = "noon"
    elif 14 <= hour <= 17:
        bucket = "afternoon"
    elif 18 <= hour <= 22:
        bucket = "evening"
    else:
        bucket = "late"

    zh = {
        "morning": "早安",
        "noon": "中午好",
        "afternoon": "下午好",
        "evening": "晚上好",
        "late": "夜深了",
    }
    en = {
        "morning": "Good morning",
        "noon": "Good noon",
        "afternoon": "Good afternoon",
        "evening": "Good evening",
        "late": "Late-night check-in",
    }
    return (en if lang == "en" else zh)[bucket]


def read_lang_prompt(cfg: "Config", name: str) -> str:
    """Prefer ``prompts/<name>.<lang>.md``; fall back to ``prompts/<name>.md``."""
    base = cfg.project_root / "prompts"
    primary = base / f"{name}.{cfg.pet_language}.md"
    fallback = base / f"{name}.md"
    path = primary if primary.exists() else fallback
    return path.read_text(encoding="utf-8")
