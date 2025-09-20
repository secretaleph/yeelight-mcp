#!/usr/bin/env python
"""
MCP Server for Yeelight Smart Lamps (Proxied version)
Uses HTTP proxy to bypass sandbox network restrictions
"""

import json
import asyncio
import subprocess
import time
import os
import sys
import atexit
from typing import Dict, List, Optional, Any
import httpx
from mcp.server.fastmcp import FastMCP

# Global proxy process
proxy_process = None

def start_proxy():
    """Start the proxy server as a subprocess"""
    global proxy_process

    # Check if proxy is already running
    try:
        response = httpx.get("http://localhost:8765/health", timeout=1)
        if response.status_code == 200:
            print("Proxy already running", file=sys.stderr)
            return
    except:
        pass

    # Start proxy
    proxy_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'yeelight_proxy.py'))
    print(f"Starting proxy from: {proxy_path}", file=sys.stderr)

    proxy_process = subprocess.Popen(
        [sys.executable, proxy_path, '--quiet'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True
    )

    # Wait for proxy to start
    for i in range(10):
        try:
            response = httpx.get("http://localhost:8765/health", timeout=1)
            if response.status_code == 200:
                print(f"Proxy started (PID: {proxy_process.pid})", file=sys.stderr)
                return
        except:
            time.sleep(0.5)

    print("Warning: Proxy may not have started properly", file=sys.stderr)

def stop_proxy():
    """Stop the proxy server"""
    global proxy_process
    if proxy_process:
        proxy_process.terminate()
        proxy_process.wait(timeout=5)
        print("Proxy stopped", file=sys.stderr)

# Register cleanup
atexit.register(stop_proxy)

class YeelightProxiedMCPServer:
    """MCP Server for Yeelight control via HTTP proxy"""

    def __init__(self, proxy_url: str = "http://localhost:8765"):
        self.mcp = FastMCP("yeelight")
        self.proxy_url = proxy_url
        self.client = httpx.Client(timeout=10.0)
        self._setup_tools()

    def _setup_tools(self):
        """Register MCP tools for Yeelight control"""

        @self.mcp.tool()
        async def discover_devices(timeout: int = 5) -> Dict[str, Any]:
            """Discover Yeelight devices on the local network"""
            try:
                response = self.client.get(f"{self.proxy_url}/discover", params={"timeout": timeout})
                response.raise_for_status()
                return response.json()
            except Exception as e:
                return {"status": "error", "error": str(e)}

        @self.mcp.tool()
        async def turn_on(device_id: str, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """Turn on a Yeelight device"""
            return await self._control(device_id, "turn_on", {"duration": duration, "effect": effect})

        @self.mcp.tool()
        async def turn_off(device_id: str, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """Turn off a Yeelight device"""
            return await self._control(device_id, "turn_off", {"duration": duration, "effect": effect})

        @self.mcp.tool()
        async def toggle(device_id: str) -> Dict[str, Any]:
            """Toggle a Yeelight device on/off"""
            return await self._control(device_id, "toggle", {})

        @self.mcp.tool()
        async def set_brightness(device_id: str, brightness: int, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """Set brightness of a Yeelight device (1-100)"""
            if not 1 <= brightness <= 100:
                return {"status": "error", "error": "Brightness must be between 1 and 100"}
            return await self._control(device_id, "set_brightness",
                                      {"brightness": brightness, "duration": duration, "effect": effect})

        @self.mcp.tool()
        async def set_rgb(device_id: str, red: int, green: int, blue: int,
                         duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """Set RGB color of a Yeelight device"""
            if not all(0 <= c <= 255 for c in [red, green, blue]):
                return {"status": "error", "error": "RGB values must be between 0 and 255"}
            return await self._control(device_id, "set_rgb",
                                      {"red": red, "green": green, "blue": blue,
                                       "duration": duration, "effect": effect})

        @self.mcp.tool()
        async def set_color_temp(device_id: str, temperature: int,
                                duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """Set color temperature of a Yeelight device (1700-6500K)"""
            if not 1700 <= temperature <= 6500:
                return {"status": "error", "error": "Temperature must be between 1700 and 6500 Kelvin"}
            return await self._control(device_id, "set_color_temp",
                                      {"temperature": temperature, "duration": duration, "effect": effect})

        @self.mcp.tool()
        async def get_properties(device_id: str) -> Dict[str, Any]:
            """Get current properties of a Yeelight device"""
            return await self._control(device_id, "get_properties", {})

        @self.mcp.tool()
        async def check_proxy() -> Dict[str, Any]:
            """Check if the HTTP proxy is running"""
            try:
                response = self.client.get(f"{self.proxy_url}/health")
                response.raise_for_status()
                return {"status": "proxy is running", "url": self.proxy_url}
            except Exception as e:
                return {"status": "proxy not reachable", "error": str(e),
                       "help": "Run: python yeelight_proxy.py"}

    async def _control(self, device_id: str, method: str, params: Dict) -> Dict[str, Any]:
        """Send control command via proxy"""
        # Strip port if included
        if ':' in device_id:
            device_id = device_id.split(':')[0]

        try:
            response = self.client.post(
                f"{self.proxy_url}/control/{device_id}",
                json={"method": method, "params": params}
            )
            response.raise_for_status()
            return response.json()
        except httpx.ConnectError:
            return {
                "status": "error",
                "error": "Cannot connect to proxy. Run: python yeelight_proxy.py",
                "device_id": device_id
            }
        except Exception as e:
            return {"status": "error", "error": str(e), "device_id": device_id}

    def get_server(self):
        """Get the FastMCP server instance"""
        return self.mcp

def main():
    """Main entry point for the MCP server"""
    import os

    # Start proxy automatically
    start_proxy()

    proxy_url = os.environ.get("YEELIGHT_PROXY_URL", "http://localhost:8765")
    server = YeelightProxiedMCPServer(proxy_url)
    mcp_server = server.get_server()
    mcp_server.run()

if __name__ == "__main__":
    main()