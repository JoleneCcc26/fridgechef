"""FridgeChef — a multi-agent assistant that turns leftover ingredients into
allergen-safe recipes. See README.md for architecture."""

__version__ = "1.0.0"

# Expose the ADK agent so `adk web` / `adk run` can discover it. We surface both
# `agent` and `root_agent` at the package level so either ADK discovery style
# works. Imported defensively: the offline demo and the test suite must keep
# working even when google-adk is not installed.
try:  # pragma: no cover - optional dependency
    from . import agent  # noqa: F401
    root_agent = agent.root_agent
except Exception:  # ImportError, or ADK present but misconfigured
    agent = None
    root_agent = None
