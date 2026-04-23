"""Shared builder for ClaudeAgentOptions (pet greeting + chat use the same)."""
from __future__ import annotations

from claude_agent_sdk import ClaudeAgentOptions

from src.config import Config
from src.server import get_daily_server

from .i18n import read_lang_prompt


def _load_system_prompt(cfg: Config) -> str:
    """Load system + persona prompts for the configured language.

    Uses ``str.replace`` rather than ``str.format`` because these are user-editable
    — a stray ``{`` in persona.md would otherwise crash the whole app.
    """
    system_md = read_lang_prompt(cfg, "system")

    # Persona: prefer persona.<lang>.md, then persona.md
    persona_md = ""
    lang_persona = cfg.project_root / "prompts" / f"persona.{cfg.pet_language}.md"
    persona_file = lang_persona if lang_persona.exists() else cfg.persona_path
    if persona_file.exists():
        persona_md = persona_file.read_text(encoding="utf-8").replace("{pet_name}", cfg.pet_name)

    return system_md.replace("{pet_name}", cfg.pet_name).replace("{persona}", persona_md)


def build_options(cfg: Config, *, max_turns: int | None, permission_mode: str) -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        model=cfg.claude_model,
        system_prompt=_load_system_prompt(cfg),
        mcp_servers={"daily": get_daily_server()},
        allowed_tools=["mcp__daily__*"],
        tools=[],
        max_turns=max_turns,
        permission_mode=permission_mode,
        cwd=str(cfg.project_root),
    )
