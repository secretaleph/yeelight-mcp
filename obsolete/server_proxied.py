#!/usr/bin/env python
"""
MCP Server for Yeelight Smart Lamps (Proxied version).

Uses HTTP proxy to bypass sandbox network restrictions.
Clean architecture with separation of concerns:
- This module handles MCP protocol
- HTTP proxy handles network bridging
- Controller handles device logic
"""

import json
import asyncio
import subprocess
import time
import os
import sys
import atexit
import signal
from typing import Dict, List, Optional, Any
import httpx
from fastmcp import FastMCP

# Global proxy process
proxy_process = None


def start_proxy():
    """Start the HTTP proxy server as a subprocess."""
    global proxy_process

    # Check if proxy is already running
    try:
        response = httpx.get("http://localhost:8765/health", timeout=1)
        if response.status_code == 200:
            print("Proxy already running", file=sys.stderr)
            return
    except:
        pass

    # Build the path to the HTTP proxy module
    proxy_module = "yeelight_mcp.http_proxy"

    print(f"Starting HTTP proxy...", file=sys.stderr)

    # Start proxy using uv run for consistency
    # Get project directory (parent of yeelight_mcp package)
    project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    proxy_process = subprocess.Popen(
        ["uv", "run", "--directory", project_dir, "python", "-m", proxy_module, "--quiet"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True
    )

    # Wait for proxy to start
    for i in range(20):  # Give it up to 10 seconds
        try:
            response = httpx.get("http://localhost:8765/health", timeout=1)
            if response.status_code == 200:
                print(f"Proxy started successfully (PID: {proxy_process.pid})", file=sys.stderr)
                return
        except:
            time.sleep(0.5)

    print("Warning: Proxy may not have started properly", file=sys.stderr)


def stop_proxy():
    """Stop the proxy server gracefully."""
    global proxy_process
    if proxy_process:
        try:
            # Send SIGTERM for graceful shutdown
            proxy_process.terminate()
            proxy_process.wait(timeout=5)
            print("Proxy stopped gracefully", file=sys.stderr)
        except subprocess.TimeoutExpired:
            # Force kill if it doesn't stop gracefully
            proxy_process.kill()
            proxy_process.wait()
            print("Proxy force stopped", file=sys.stderr)
        except Exception as e:
            print(f"Error stopping proxy: {e}", file=sys.stderr)
        finally:
            proxy_process = None


# Register cleanup handlers
atexit.register(stop_proxy)


def signal_handler(signum, frame):
    """Handle termination signals."""
    print(f"Received signal {signum}, shutting down...", file=sys.stderr)
    stop_proxy()
    sys.exit(0)


# Register signal handlers for graceful shutdown
signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)


class YeelightProxiedMCPServer:
    """MCP Server for Yeelight control via HTTP proxy."""

    def __init__(self, proxy_url: str = "http://localhost:8765"):
        self.mcp = FastMCP("yeelight")
        self.proxy_url = proxy_url
        self.client = httpx.Client(timeout=10.0)
        self._setup_tools()
        self._setup_resources()

    def _setup_resources(self):
        """Set up MCP resources."""

        @self.mcp.resource("devices://list")
        async def list_devices() -> str:
            """List all discovered Yeelight devices."""
            try:
                response = self.client.get(f"{self.proxy_url}/devices")
                response.raise_for_status()
                data = response.json()

                if data.get("status") == "success":
                    devices = data.get("devices", [])
                    if not devices:
                        return "No devices discovered yet. Use discover_devices tool first."

                    lines = ["Discovered Yeelight Devices:"]
                    for device in devices:
                        name = device.get("name", "Unknown")
                        ip = device.get("ip")
                        model = device.get("model", "Unknown model")
                        power = device.get("power", "unknown")
                        lines.append(f"  - {name} ({ip}) - Model: {model}, Power: {power}")
                    return "\n".join(lines)
                else:
                    return f"Error: {data.get('error', 'Unknown error')}"
            except Exception as e:
                return f"Failed to list devices: {str(e)}"

        @self.mcp.resource("device://{device_id}/status")
        async def device_status(device_id: str) -> str:
            """Get status of a specific Yeelight device."""
            try:
                # Strip port if included
                if ':' in device_id:
                    device_id = device_id.split(':')[0]

                result = await self._control(device_id, "get_properties", {})

                if result.get("status") == "success":
                    props = result.get("properties", {})
                    lines = [f"Device {device_id} Status:"]
                    for key, value in props.items():
                        lines.append(f"  {key}: {value}")
                    return "\n".join(lines)
                else:
                    return f"Error: {result.get('error', 'Unknown error')}"
            except Exception as e:
                return f"Failed to get device status: {str(e)}"

    def _setup_tools(self):
        """Register MCP tools for Yeelight control."""

        @self.mcp.tool()
        async def discover_devices(timeout: int = 5) -> Dict[str, Any]:
            """Discover Yeelight devices on the local network."""
            try:
                response = self.client.get(
                    f"{self.proxy_url}/discover",
                    params={"timeout": timeout}
                )
                response.raise_for_status()
                return response.json()
            except httpx.ConnectError:
                return {
                    "status": "error",
                    "error": "Cannot connect to proxy. The proxy should start automatically.",
                    "help": "If proxy doesn't start, run manually: python -m yeelight_mcp.http_proxy"
                }
            except Exception as e:
                return {"status": "error", "error": str(e)}

        @self.mcp.tool()
        async def turn_on(device_id: str, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """Turn on a Yeelight device."""
            return await self._control(device_id, "turn_on", {"duration": duration, "effect": effect})

        @self.mcp.tool()
        async def turn_off(device_id: str, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """Turn off a Yeelight device."""
            return await self._control(device_id, "turn_off", {"duration": duration, "effect": effect})

        @self.mcp.tool()
        async def toggle(device_id: str) -> Dict[str, Any]:
            """Toggle a Yeelight device on/off."""
            return await self._control(device_id, "toggle", {})

        @self.mcp.tool()
        async def set_brightness(device_id: str, brightness: int,
                                duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """Set brightness of a Yeelight device (1-100)."""
            if not 1 <= brightness <= 100:
                return {"status": "error", "error": "Brightness must be between 1 and 100"}
            return await self._control(device_id, "set_brightness",
                                      {"brightness": brightness, "duration": duration, "effect": effect})

        @self.mcp.tool()
        async def set_rgb(device_id: str, red: int, green: int, blue: int,
                         duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """Set RGB color of a Yeelight device."""
            if not all(0 <= c <= 255 for c in [red, green, blue]):
                return {"status": "error", "error": "RGB values must be between 0 and 255"}
            return await self._control(device_id, "set_rgb",
                                      {"red": red, "green": green, "blue": blue,
                                       "duration": duration, "effect": effect})

        @self.mcp.tool()
        async def set_hsv(device_id: str, hue: int, saturation: int,
                         duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """Set HSV color of a Yeelight device (hue: 0-360, saturation: 0-100)."""
            if not (0 <= hue <= 360 and 0 <= saturation <= 100):
                return {"status": "error", "error": "Hue must be 0-360, saturation must be 0-100"}
            return await self._control(device_id, "set_hsv",
                                      {"hue": hue, "saturation": saturation,
                                       "duration": duration, "effect": effect})

        @self.mcp.tool()
        async def set_color_temp(device_id: str, temperature: int,
                                duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """Set color temperature of a Yeelight device (1700-6500K)."""
            if not 1700 <= temperature <= 6500:
                return {"status": "error", "error": "Temperature must be between 1700 and 6500 Kelvin"}
            return await self._control(device_id, "set_color_temp",
                                      {"temperature": temperature, "duration": duration, "effect": effect})

        @self.mcp.tool()
        async def get_properties(device_id: str) -> Dict[str, Any]:
            """Get current properties of a Yeelight device."""
            return await self._control(device_id, "get_properties", {})

        @self.mcp.tool()
        async def check_proxy() -> Dict[str, Any]:
            """Check if the HTTP proxy is running."""
            try:
                response = self.client.get(f"{self.proxy_url}/health")
                response.raise_for_status()
                data = response.json()
                return {
                    "status": "success",
                    "proxy_status": data.get("status", "unknown"),
                    "service": data.get("service", "yeelight-proxy"),
                    "url": self.proxy_url
                }
            except Exception as e:
                return {
                    "status": "error",
                    "proxy_status": "not reachable",
                    "error": str(e),
                    "help": "Proxy should start automatically. If not, run: python -m yeelight_mcp.http_proxy"
                }

    async def _control(self, device_id: str, method: str, params: Dict) -> Dict[str, Any]:
        """Send control command via proxy."""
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
                "error": "Cannot connect to proxy. It should start automatically.",
                "device_id": device_id,
                "help": "If proxy doesn't start, run manually: python -m yeelight_mcp.http_proxy"
            }
        except Exception as e:
            return {"status": "error", "error": str(e), "device_id": device_id}

    def get_server(self):
        """Get the FastMCP server instance."""
        return self.mcp


def main():
    """Main entry point for the MCP server."""
    # Start proxy automatically
    start_proxy()

    # Allow override of proxy URL via environment
    proxy_url = os.environ.get("YEELIGHT_PROXY_URL", "http://localhost:8765")

    # Create and run MCP server
    server = YeelightProxiedMCPServer(proxy_url)
    mcp_server = server.get_server()

    try:
        mcp_server.run()
    finally:
        # Ensure proxy is stopped on exit
        stop_proxy()


if __name__ == "__main__":
    main()