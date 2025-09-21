#!/usr/bin/env python
"""
Standalone HTTP proxy server for Yeelight control.
Run this independently, then Claude Desktop can connect to it.
"""

import asyncio
import uvicorn
from yeelight_mcp.unified_server import app, controller

if __name__ == "__main__":
    print("Starting standalone Yeelight HTTP proxy on http://localhost:8766")
    print("This runs independently from Claude Desktop")
    print("Claude Desktop will connect to this via MCP tools")

    # Run just the HTTP server, no MCP
    uvicorn.run(
        app,
        host="0.0.0.0",  # Listen on all interfaces (or use "127.0.0.1" for local only)
        port=8766,
        log_level="info"
    )