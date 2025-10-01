#!/bin/bash

# Yeelight MCP Server launcher
# Starts HTTP proxy in background, then runs MCP client for Claude Desktop

# Function to cleanup on exit
cleanup() {
    kill $PROXY_PID 2>/dev/null
    wait $PROXY_PID 2>/dev/null
    exit 0
}

# Set up signal handlers
trap cleanup SIGINT SIGTERM

# Check if proxy port is already in use, kill it if so
if lsof -Pi :8766 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    lsof -Pi :8766 -sTCP:LISTEN -t | xargs kill -9 2>/dev/null
    sleep 1
fi

# Start HTTP proxy in background (redirect output to log file to avoid JSON parse errors)
cd "$(dirname "$0")"
if command -v uv &> /dev/null; then
    uv run python -m yeelight_mcp.http_proxy >> /tmp/yeelight-proxy.log 2>&1 &
else
    python -m yeelight_mcp.http_proxy >> /tmp/yeelight-proxy.log 2>&1 &
fi
PROXY_PID=$!

# Wait for proxy to start
sleep 2

# Check if proxy is running
if ! kill -0 $PROXY_PID 2>/dev/null; then
    exit 1
fi

# Start MCP client (this communicates with Claude Desktop via stdio)
if command -v uv &> /dev/null; then
    exec uv run python -m yeelight_mcp.mcp_client
else
    exec python -m yeelight_mcp.mcp_client
fi
