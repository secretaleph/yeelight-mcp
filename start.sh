#!/bin/bash

# Yeelight MCP Server launcher
# When run standalone: starts both HTTP proxy and MCP client
# When run by Claude Desktop: just starts MCP client (proxy should already be running)

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🚀 Yeelight MCP Server Launcher${NC}"
echo "=================================="

# Function to cleanup on exit
cleanup() {
    echo -e "\n${YELLOW}👋 Shutting down...${NC}"
    kill $PROXY_PID 2>/dev/null
    wait $PROXY_PID 2>/dev/null
    exit 0
}

# Set up signal handlers
trap cleanup SIGINT SIGTERM

# Check if proxy port is already in use
if lsof -Pi :8766 -sTCP:LISTEN -t >/dev/null ; then
    echo -e "${YELLOW}⚠️  Port 8766 is already in use. Killing existing process...${NC}"
    lsof -Pi :8766 -sTCP:LISTEN -t | xargs kill -9
    sleep 1
fi

# Start HTTP proxy in background
echo -e "${GREEN}1️⃣  Starting HTTP proxy on http://localhost:8766...${NC}"
if command -v uv &> /dev/null; then
    uv run python -m yeelight_mcp.http_proxy &
else
    python -m yeelight_mcp.http_proxy &
fi
PROXY_PID=$!

# Wait for proxy to start
sleep 2

# Check if proxy is running
if ! kill -0 $PROXY_PID 2>/dev/null; then
    echo -e "${RED}❌ Failed to start HTTP proxy${NC}"
    exit 1
fi

echo -e "${GREEN}✅ HTTP proxy is running (PID: $PROXY_PID)${NC}"
echo ""

# Start MCP client (this will show the FastMCP splash)
echo -e "${GREEN}2️⃣  Starting MCP client for Claude Desktop...${NC}"
echo "=================================="
echo ""

if command -v uv &> /dev/null; then
    uv run python -m yeelight_mcp.mcp_client
else
    python -m yeelight_mcp.mcp_client
fi

# When MCP client exits, clean up
cleanup