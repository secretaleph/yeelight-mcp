#!/bin/bash
cd /Users/asmirnov/Projects/vibes/yeelight-mcp
source .venv/bin/activate

# Start proxy in background
python -m yeelight_mcp.proxy &
PROXY_PID=$!

# Give proxy time to start
sleep 2

# Run MCP server in foreground
python -m yeelight_mcp.server

# Cleanup proxy when MCP exits
kill $PROXY_PID 2>/dev/null