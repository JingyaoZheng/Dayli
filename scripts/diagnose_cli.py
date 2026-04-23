"""Run the bundled Claude Code CLI once and print its raw stderr.

Uses the same env resolution as the pet (dotenv + os.environ), so what the CLI
sees here mirrors what summary_flow.py sees at runtime. Helps isolate whether
the daily-summary failures are auth / endpoint / model compatibility issues.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

import claude_agent_sdk

CLI = Path(claude_agent_sdk.__file__).parent / "_bundled" / "claude.exe"

if not CLI.exists():
    sys.exit(f"bundled CLI not found at {CLI}")

base = os.environ.get("ANTHROPIC_BASE_URL", "").strip() or "(official)"
auth = os.environ.get("ANTHROPIC_AUTH_TOKEN", "").strip()
apik = os.environ.get("ANTHROPIC_API_KEY", "").strip()
model = os.environ.get("CLAUDE_MODEL", "").strip() or "(default)"

print(f"CLI path:    {CLI}")
print(f"BASE_URL:    {base}")
print(f"AUTH_TOKEN:  {'set (' + str(len(auth)) + ' chars)' if auth else 'EMPTY'}")
print(f"API_KEY:     {'set (' + str(len(apik)) + ' chars)' if apik else 'EMPTY'}")
print(f"MODEL:       {model}")
print("-" * 60)

cmd = [str(CLI), "--print", "--output-format", "text"]
if model and model != "(default)":
    cmd += ["--model", model]
cmd.append("Reply with exactly: pong")

# Inherit env so no secrets touch argv.
proc = subprocess.run(
    cmd,
    capture_output=True,
    text=True,
    env=os.environ,
    timeout=60,
)
print(f"exit code:   {proc.returncode}")
print("--- stdout ---")
print(proc.stdout)
print("--- stderr ---")
print(proc.stderr)
