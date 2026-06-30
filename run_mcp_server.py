#!/usr/bin/env python3
"""
run_mcp_server.py — standalone launcher for the FridgeChef MCP server.

MCP chat clients (e.g. Claude Desktop) start a server by running ONE command.
They don't use Python's `-m`, and they may launch from any working directory, so
this launcher puts the repo root on sys.path and then starts the FastMCP server
over stdio. Point your MCP client's `command`/`args` at this file.

See MCP_CLIENT_SETUP.md for the exact configuration.
"""
import os
import sys

# Make the `fridgechef` package importable no matter where we're launched from.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fridgechef.mcp_server.server import mcp  # noqa: E402

if __name__ == "__main__":
    # Speak MCP over stdio — exactly what an MCP chat client expects.
    mcp.run(transport="stdio")
