"""Morning greeting orchestration.

Fired at app launch if the pet hasn't greeted today yet and we're inside the
configured hour window. Drives ``query()`` with ``prompts/greeting.md``,
extracts ``<BUBBLE>`` + ``<MARKDOWN>`` from the LLM's final assistant text,
emits the bubble into the pet window.

The LLM calls the write tools itself — we don't re-invoke them here unless
the LLM somehow skipped `write_markdown_log` (safety net).
"""
from __future__ import annotations

import logging
import re
from datetime import timedelta
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    query,
)

from src.config import Config

from .claude_options import build_options
from .cli_lock import mark_greeting_finished, mark_greeting_started
from .i18n import read_lang_prompt, t, time_greeting
from .state import State

log = logging.getLogger(__name__)

_BUBBLE_RE = re.compile(r"<BUBBLE>(.*?)</BUBBLE>", re.DOTALL | re.IGNORECASE)
_MARKDOWN_RE = re.compile(r"<MARKDOWN>(.*?)</MARKDOWN>", re.DOTALL | re.IGNORECASE)


# Short, human-friendly labels for each daily-flow tool the LLM calls. Shown
# in the pet's busy pill so the user can see *which* data source is being
# touched right now. Unknown tools fall through to the raw name — better to
# show noise than nothing.
_TOOL_LABELS_ZH: dict[str, str] = {
    "mcp__daily__fetch_github_activity": "读取 GitHub 动态",
    "mcp__daily__fetch_zotero_recent": "读取 Zotero 论文",
    "mcp__daily__fetch_notion_unfinished_tasks": "读取 Notion 任务",
    "mcp__daily__fetch_notion_edits": "读取 Notion 改动",
    "mcp__daily__fetch_calendar_tomorrow": "读取日历事件",
    "mcp__daily__fetch_claude_code_transcripts": "读取 Claude Code 记录",
    "mcp__daily__fetch_chatgpt_export": "读取 ChatGPT 导出",
    "mcp__daily__fetch_claude_ai_export": "读取 claude.ai 导出",
    "mcp__daily__write_markdown_log": "写本地日志",
    "mcp__daily__write_notion_journal_entry": "写 Notion 日志",
    "mcp__daily__send_summary_email": "发送邮件",
}
_TOOL_LABELS_EN: dict[str, str] = {
    "mcp__daily__fetch_github_activity": "Reading GitHub activity",
    "mcp__daily__fetch_zotero_recent": "Reading Zotero",
    "mcp__daily__fetch_notion_unfinished_tasks": "Reading Notion tasks",
    "mcp__daily__fetch_notion_edits": "Reading Notion edits",
    "mcp__daily__fetch_calendar_tomorrow": "Reading calendar",
    "mcp__daily__fetch_claude_code_transcripts": "Reading Claude Code logs",
    "mcp__daily__fetch_chatgpt_export": "Reading ChatGPT export",
    "mcp__daily__fetch_claude_ai_export": "Reading claude.ai export",
    "mcp__daily__write_markdown_log": "Writing local log",
    "mcp__daily__write_notion_journal_entry": "Writing Notion journal",
    "mcp__daily__send_summary_email": "Sending email",
}


def _tool_label(tool_name: str, lang: str) -> str:
    table = _TOOL_LABELS_EN if lang == "en" else _TOOL_LABELS_ZH
    return table.get(tool_name, tool_name.replace("mcp__daily__", "").replace("_", " "))


def _load_user_style_guide(cfg: Config) -> str:
    """User-editable addendum injected into the greeting prompt as
    ``{user_style_guide}``. Lives at ``prompts/report_style.<lang>.md`` (or
    ``report_style.md`` as a fallback). Missing file → empty string → no-op.

    Wrapping the content in a clearly-labelled block so the LLM treats it as
    an override, not ambient context.
    """
    base = cfg.project_root / "prompts"
    primary = base / f"report_style.{cfg.pet_language}.md"
    fallback = base / "report_style.md"
    path = primary if primary.exists() else (fallback if fallback.exists() else None)
    if path is None:
        return ""
    try:
        body = path.read_text(encoding="utf-8").strip()
    except OSError:
        log.exception("failed to read %s", path)
        return ""
    if not body:
        return ""
    header = "## 用户风格要求（最高优先级，覆盖默认结构/用词）" if cfg.pet_language != "en" else "## User style requirements (highest priority — overrides default structure/wording)"
    return f"{header}\n\n{body}"


def _format_greeting_prompt(cfg: Config, date_iso: str) -> str:
    tmpl = read_lang_prompt(cfg, "greeting")

    from datetime import datetime

    since_iso, until_iso = cfg.window_for_date(date_iso)
    tomorrow_iso = (datetime.fromisoformat(date_iso) + timedelta(days=2)).date().isoformat()
    today_iso = (datetime.fromisoformat(date_iso) + timedelta(days=1)).date().isoformat()

    now = cfg.local_now()
    greeting_word = time_greeting(cfg.pet_language, now.hour)
    # Format shown in the report's "generated at" footer. Includes the IANA
    # timezone name so "07:15" is unambiguous across BST/GMT transitions.
    gen_time = f"{now.strftime('%Y-%m-%d %H:%M')} {cfg.timezone}"

    return tmpl.format(
        today_iso=today_iso,
        date_iso=date_iso,
        tomorrow_iso=tomorrow_iso,
        since_iso=since_iso,
        until_iso=until_iso,
        local_tz=str(cfg.timezone),
        greeting_word=greeting_word,
        local_hour=now.hour,
        gen_time=gen_time,
        user_style_guide=_load_user_style_guide(cfg),
    )


async def _compose_greeting(cfg: Config, date_iso: str, on_tool_use=None) -> tuple[str, str, str]:
    """Run the daily query. Returns (bubble_tldr, markdown, cost_footer)."""
    prompt = _format_greeting_prompt(cfg, date_iso)
    options = build_options(cfg, max_turns=15, permission_mode="bypassPermissions")

    accumulated: list[str] = []
    cost_footer = ""
    async for msg in query(prompt=prompt, options=options):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, ToolUseBlock) and on_tool_use is not None:
                    on_tool_use(block.name)
                elif isinstance(block, TextBlock) and block.text:
                    accumulated.append(block.text)
        elif isinstance(msg, ResultMessage):
            if msg.subtype != "success":
                raise RuntimeError(f"greeting query ended: {msg.subtype}")
            cost_footer = _format_cost_footer(msg)
            log.info("greeting cost: %s", cost_footer)

    full = "".join(accumulated)
    m_bubble = _BUBBLE_RE.search(full)
    m_md = _MARKDOWN_RE.search(full)

    if not m_bubble or not m_md:
        log.warning("LLM output missing BUBBLE/MARKDOWN tags; raw head: %r", full[:500])
        # Degrade: bubble = first line, markdown = everything
        first_line = full.strip().split("\n", 1)[0][:30] if full.strip() else "早安，日报生成但格式异常"
        return first_line, full, cost_footer

    return m_bubble.group(1).strip(), m_md.group(1).strip(), cost_footer


def _format_cost_footer(msg: ResultMessage) -> str:
    usage = msg.usage or {}
    in_tok = usage.get("input_tokens") or 0
    out_tok = usage.get("output_tokens") or 0
    duration_s = (msg.duration_api_ms or msg.duration_ms or 0) / 1000.0
    if msg.total_cost_usd is None:
        return f"cost=unavailable · {in_tok}→{out_tok} tok · {duration_s:.1f}s"
    return f"cost=${msg.total_cost_usd:.4f} · {in_tok}→{out_tok} tok · {duration_s:.1f}s"


def _ensure_markdown_written(cfg: Config, date_iso: str, markdown: str) -> None:
    """If the LLM somehow skipped write_markdown_log, write it ourselves."""
    log_path = cfg.logs_dir / f"{date_iso}.md"
    if log_path.exists():
        return
    cfg.logs_dir.mkdir(parents=True, exist_ok=True)
    log_path.write_text(markdown, encoding="utf-8")
    log.info("safety-net wrote %s (LLM did not call write_markdown_log)", log_path)


def _append_cost_to_log(cfg: Config, date_iso: str, footer: str) -> None:
    """Append the per-run cost footer to the day's markdown log, regardless of
    which side wrote it (LLM-called tool or our safety-net). Idempotent-ish —
    if a rerun happens the footer appears twice, which is the honest record.

    Appended as a plain italic line (no leading ``---``). The LLM's markdown
    now ends with its own ``---`` + ``_生成于 …_`` stamp, so adding another
    separator here would produce two rules stacked on top of each other. The
    cost line just tucks in under the generation stamp as a second meta row.
    """
    if not footer:
        return
    log_path = cfg.logs_dir / f"{date_iso}.md"
    if not log_path.exists():
        return
    try:
        with log_path.open("a", encoding="utf-8") as f:
            f.write(f"\n_{footer}_\n")
    except OSError:
        log.exception("failed to append cost footer to %s", log_path)


def greeting_status_label(state: State, cfg: Config, lang: str) -> str:
    """Human-readable one-liner for the tray menu's scheduler status row.

    Three states:
    - already greeted today → checkmark
    - not greeted today + current time < target → clock + next fire time
    - not greeted today + current time >= target → hourglass (scheduler will
      fire within 60 s; this is the "pet just launched + past target" case).
    """
    now = cfg.local_now()
    today = now.date().isoformat()
    if state.last_greeted_date == today:
        return t(lang, "greeting_status_done")
    target_dt = _target_datetime(cfg, now)
    if now >= target_dt:
        return t(lang, "greeting_status_pending")
    return t(lang, "greeting_status_scheduled", time=target_dt.strftime("%H:%M"))


def _parse_greeting_time(raw: str) -> tuple[int, int]:
    """Parse a ``HH:MM`` string. Falls back to 08:00 on any malformed input so
    a typo in the env var never crashes the scheduler."""
    try:
        h_str, m_str = raw.strip().split(":", 1)
        h, m = int(h_str), int(m_str)
        if 0 <= h <= 23 and 0 <= m <= 59:
            return h, m
    except (ValueError, AttributeError):
        pass
    log.warning("Invalid PET_GREETING_TIME %r; defaulting to 08:00", raw)
    return 8, 0


def _target_datetime(cfg: Config, now: "datetime") -> "datetime":
    h, m = _parse_greeting_time(cfg.pet_greeting_time)
    return now.replace(hour=h, minute=m, second=0, microsecond=0)


async def maybe_run_morning_greeting(
    pet_window,
    chat_window,
    state: State,
    state_path: Path,
    cfg: Config,
    force: bool = False,
) -> None:
    """Check gating; if should greet, run the greeting flow and update state.

    Gating is deliberately narrow here — the scheduler owns the timing
    decision. This function's only gate (besides ``force``) is the
    already-greeted-today guard, which double-safes against the scheduler
    firing twice for the same day during clock skew / manual re-trigger.
    """
    now = cfg.local_now()
    today = now.date().isoformat()

    if not force and state.last_greeted_date == today:
        log.info("already greeted today (%s), skipping", today)
        return

    yesterday = (now - timedelta(days=1)).date().isoformat()
    greeting_word = time_greeting(cfg.pet_language, now.hour)
    lang = cfg.pet_language

    # Immediate hello while we wait for the LLM
    pet_window.speech_requested.emit(
        t(lang, "greeting_in_progress", date=yesterday, greeting_word=greeting_word)
    )

    # Visual "in progress" pill — stays up for the whole flow, updates as
    # each tool fires, and is the user-visible signal that the report is
    # genuinely being generated right now (vs. the bubble which auto-closes).
    pet_window.show_busy(t(lang, "busy_starting"))
    tool_count = [0]  # mutable box so the closure can update it

    # Serialise against the chat's ClaudeSDKClient — see gui/cli_lock.py.
    mark_greeting_started()
    try:
        def _on_tool(name: str) -> None:
            tool_count[0] += 1
            label = _tool_label(name, lang)
            log.info("tool_use (%d): %s", tool_count[0], name)
            pet_window.update_busy(
                t(lang, "busy_step", step=tool_count[0], label=label)
            )

        bubble, markdown, cost_footer = await _compose_greeting(cfg, yesterday, on_tool_use=_on_tool)
        # Tools finished — flip the pill to "composing" while the LLM writes
        # the final markdown answer (which takes the longest, 20-40s of the run).
        pet_window.update_busy(t(lang, "busy_composing"))

        _ensure_markdown_written(cfg, yesterday, markdown)
        _append_cost_to_log(cfg, yesterday, cost_footer)

        pet_window.speech_requested.emit(bubble)
        if chat_window is not None:
            chat_window.append_greeting_summary(markdown)
            if cost_footer:
                chat_window.append_status_line(cost_footer)

        state.last_greeted_date = today
        state.save(state_path)
        log.info("morning greeting done for %s", yesterday)

    except Exception as e:
        log.exception("morning greeting failed")
        pet_window.speech_requested.emit(t(lang, "greeting_failed", error=type(e).__name__))
        # Don't update last_greeted_date — let it retry next launch or via tray menu.
    finally:
        pet_window.hide_busy()
        mark_greeting_finished()


async def start_greeting_scheduler(
    pet_window,
    chat_window,
    state: State,
    state_path: Path,
    cfg: Config,
) -> None:
    """Long-running task: fire the morning greeting at ``cfg.pet_greeting_time``.

    Three cases the polling loop handles uniformly:

    * Pet launched **before** today's target — we wait; fire when the clock
      reaches the target (``now >= target`` becomes true).
    * Pet launched **after** today's target and hasn't greeted today yet
      (typical "first open of the day" on a late start) — the condition is
      already true so we fire on the first tick.
    * Pet already greeted today — the ``last_greeted_date == today`` guard
      inside ``maybe_run_morning_greeting`` short-circuits.

    Polling every 60 s is cheap and sidesteps DST / clock-change edge cases
    that an "exact sleep until target" calculation would have to handle.
    """
    import asyncio

    log.info(
        "greeting scheduler starting — target=%s, last_greeted=%s",
        cfg.pet_greeting_time, state.last_greeted_date,
    )
    while True:
        try:
            now = cfg.local_now()
            today = now.date().isoformat()
            if state.last_greeted_date != today and now >= _target_datetime(cfg, now):
                await maybe_run_morning_greeting(pet_window, chat_window, state, state_path, cfg)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("greeting scheduler tick failed")
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            raise
