"""Central configuration. Reads everything from the environment so no secret is
ever hard-coded (a submission requirement: never commit API keys)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Gemini model used by the ADK agents. Override with GEMINI_MODEL if you like.
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")

# App identity for the ADK runner / sessions.
APP_NAME = "fridgechef"

# Absolute path to the MCP server module, used when ADK spawns it over stdio.
PACKAGE_ROOT = Path(__file__).resolve().parent
MCP_SERVER_MODULE = "fridgechef.mcp_server.server"


def has_api_key() -> bool:
    """True if a Gemini/Google API key is available for the live agent path."""
    return bool(
        os.environ.get("GOOGLE_API_KEY")
        or os.environ.get("GEMINI_API_KEY")
    )


def python_executable() -> str:
    """The interpreter ADK should use to launch the MCP server subprocess."""
    return sys.executable or "python3"