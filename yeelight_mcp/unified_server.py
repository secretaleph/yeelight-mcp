#!/usr/bin/env python
"""
Unified Yeelight MCP Server with embedded HTTP proxy.

This single-process server runs both:
- FastAPI HTTP proxy in a background thread (for network access)
- MCP server on the main thread (for Claude Desktop communication)

No subprocess spawning needed - everything runs in one clean process.
"""

import asyncio
import logging
import sys
import threading
from typing import Dict, Any, List
from contextlib import asynccontextmanager

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastmcp import FastMCP

from .yeelight_controller import YeelightController

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger(__name__)

# Controller instance for HTTP proxy
# Will be initialized in lifespan but we create a default instance for safety
controller = None

# HTTP proxy port
PROXY_PORT = 8766


# ============================================================================
# HTTP Proxy Server (runs in background thread)
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events for HTTP server."""
    global controller
    # Create controller in this thread's async context
    controller = YeelightController()
    logger.info(f"HTTP proxy started on port {PROXY_PORT}")

    # Try initial discovery
    try:
        devices = await controller.discover_devices(timeout=3)
        logger.info(f"Initial discovery found {len(devices)} devices")
    except Exception as e:
        logger.debug(f"Initial discovery failed: {e}")

    yield

    logger.info("HTTP proxy shutting down")


app = FastAPI(
    title="Yeelight HTTP Proxy",
    lifespan=lifespan,
    docs_url=None,  # Disable docs to reduce overhead
    redoc_url=None
)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}


@app.get("/")
async def list_endpoints():
    """List all available endpoints and their methods."""
    return {
        "endpoints": {
            "GET /": "This endpoint list",
            "GET /health": "Health check",
            "GET /discover": "Discover Yeelight devices (params: timeout)",
            "GET /devices": "List discovered devices",
            "POST /control/{device_ip}": "Control a device (body: {method, params})"
        },
        "control_methods": [
            "turn_on", "turn_off", "toggle",
            "set_brightness", "set_rgb", "set_hsv",
            "set_color_temp", "get_properties",
            "start_color_flow", "stop_color_flow",
            "set_scene_color", "set_scene_hsv",
            "set_scene_ct", "set_scene_auto_delay_off"
        ],
        "example": {
            "url": "POST /control/192.168.1.100",
            "body": {
                "method": "set_brightness",
                "params": {"brightness": 50}
            }
        }
    }


@app.get("/discover")
async def discover_devices(timeout: int = 5):
    """Discover Yeelight devices on the network."""
    global controller
    try:
        # Ensure controller exists
        if controller is None:
            controller = YeelightController()
            logger.info("Created controller instance on demand")

        devices = await controller.discover_devices(timeout=timeout)
        return {
            "status": "success",
            "bulbs": [device.to_dict() for device in devices]
        }
    except Exception as e:
        logger.error(f"Discovery error: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "error": str(e)}
        )


@app.get("/devices")
async def list_devices():
    """List all discovered devices."""
    global controller
    if controller is None:
        controller = YeelightController()
    devices = controller.get_discovered_devices()
    return {
        "status": "success",
        "devices": [device.to_dict() for device in devices]
    }


@app.post("/control/{device_ip}")
async def control_device(device_ip: str, request: Request):
    """Control a Yeelight device."""
    global controller
    if controller is None:
        controller = YeelightController()

    try:
        data = await request.json()
        method = data.get('method')
        params = data.get('params', {})

        if not method:
            raise HTTPException(status_code=400, detail="Method not specified")

        # Route to controller methods
        if method == 'turn_on':
            result = await controller.turn_on(device_ip, **params)
        elif method == 'turn_off':
            result = await controller.turn_off(device_ip, **params)
        elif method == 'toggle':
            result = await controller.toggle(device_ip)
        elif method == 'set_brightness':
            result = await controller.set_brightness(
                device_ip, params['brightness'],
                **{k: v for k, v in params.items() if k != 'brightness'}
            )
        elif method == 'set_rgb':
            result = await controller.set_rgb(
                device_ip,
                params['red'], params['green'], params['blue'],
                **{k: v for k, v in params.items() if k not in ['red', 'green', 'blue']}
            )
        elif method == 'set_color_temp':
            result = await controller.set_color_temp(
                device_ip, params['temperature'],
                **{k: v for k, v in params.items() if k != 'temperature'}
            )
        elif method == 'set_hsv':
            result = await controller.set_hsv(
                device_ip,
                params['hue'], params['saturation'],
                **{k: v for k, v in params.items() if k not in ['hue', 'saturation']}
            )
        elif method == 'get_properties':
            result = await controller.get_properties(device_ip)
        elif method == 'start_color_flow':
            result = await controller.start_color_flow(
                device_ip,
                params['flow_expression'],
                params.get('count', 0)
            )
        elif method == 'stop_color_flow':
            result = await controller.stop_color_flow(device_ip)
        elif method == 'set_scene_color':
            result = await controller.set_scene_color(
                device_ip,
                params['red'], params['green'], params['blue'],
                params['brightness']
            )
        elif method == 'set_scene_hsv':
            result = await controller.set_scene_hsv(
                device_ip,
                params['hue'], params['saturation'],
                params['brightness']
            )
        elif method == 'set_scene_ct':
            result = await controller.set_scene_ct(
                device_ip,
                params['degrees'],
                params['brightness']
            )
        elif method == 'set_scene_auto_delay_off':
            result = await controller.set_scene_auto_delay_off(
                device_ip,
                params['brightness'],
                params['minutes']
            )
        else:
            raise HTTPException(status_code=400, detail=f"Unknown method: {method}")

        if result.get("status") == "error":
            return JSONResponse(status_code=500, content=result)

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Control error for {device_ip}: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "error": str(e), "device_id": device_ip}
        )


def run_http_proxy():
    """Run the HTTP proxy server in a thread."""
    # Set up asyncio event loop for this thread
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=PROXY_PORT,
        log_level="warning",  # Reduce noise
        access_log=False
    )
    server = uvicorn.Server(config)
    server.run()


# ============================================================================
# MCP Server (runs on main thread)
# ============================================================================

class YeelightMCPServer:
    """MCP Server that communicates via local HTTP proxy."""

    def __init__(self):
        self.mcp = FastMCP("yeelight")
        self.proxy_url = f"http://localhost:{PROXY_PORT}"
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
        async def start_color_flow(device_id: str, flow_expression: List[Dict], count: int = 0) -> Dict[str, Any]:
            """Start a color flow sequence on a Yeelight device.

            Args:
                device_id: Device ID or IP address
                flow_expression: List of flow transitions, each with mode, duration, and color values
                count: Number of times to repeat (0 = infinite)
            """
            return await self._control(device_id, "start_color_flow",
                                      {"flow_expression": flow_expression, "count": count})

        @self.mcp.tool()
        async def stop_color_flow(device_id: str) -> Dict[str, Any]:
            """Stop the current color flow on a Yeelight device."""
            return await self._control(device_id, "stop_color_flow", {})

        @self.mcp.tool()
        async def set_scene_color(device_id: str, red: int, green: int, blue: int, brightness: int) -> Dict[str, Any]:
            """Set a color scene on a Yeelight device."""
            if not all(0 <= c <= 255 for c in [red, green, blue]):
                return {"status": "error", "error": "RGB values must be between 0 and 255"}
            if not 1 <= brightness <= 100:
                return {"status": "error", "error": "Brightness must be between 1 and 100"}
            return await self._control(device_id, "set_scene_color",
                                      {"red": red, "green": green, "blue": blue, "brightness": brightness})

        @self.mcp.tool()
        async def set_scene_hsv(device_id: str, hue: int, saturation: int, brightness: int) -> Dict[str, Any]:
            """Set an HSV scene on a Yeelight device (hue: 0-360, saturation: 0-100, brightness: 1-100)."""
            if not (0 <= hue <= 360 and 0 <= saturation <= 100):
                return {"status": "error", "error": "Hue must be 0-360, saturation must be 0-100"}
            if not 1 <= brightness <= 100:
                return {"status": "error", "error": "Brightness must be between 1 and 100"}
            return await self._control(device_id, "set_scene_hsv",
                                      {"hue": hue, "saturation": saturation, "brightness": brightness})

        @self.mcp.tool()
        async def set_scene_ct(device_id: str, degrees: int, brightness: int) -> Dict[str, Any]:
            """Set a color temperature scene on a Yeelight device (1700-6500K, brightness: 1-100)."""
            if not 1700 <= degrees <= 6500:
                return {"status": "error", "error": "Temperature must be between 1700 and 6500 Kelvin"}
            if not 1 <= brightness <= 100:
                return {"status": "error", "error": "Brightness must be between 1 and 100"}
            return await self._control(device_id, "set_scene_ct",
                                      {"degrees": degrees, "brightness": brightness})

        @self.mcp.tool()
        async def set_scene_auto_delay_off(device_id: str, brightness: int, minutes: int) -> Dict[str, Any]:
            """Set an auto-delay-off scene on a Yeelight device."""
            if not 1 <= brightness <= 100:
                return {"status": "error", "error": "Brightness must be between 1 and 100"}
            if minutes < 1:
                return {"status": "error", "error": "Minutes must be at least 1"}
            return await self._control(device_id, "set_scene_auto_delay_off",
                                      {"brightness": brightness, "minutes": minutes})

        @self.mcp.tool()
        async def check_proxy() -> Dict[str, Any]:
            """Check if the HTTP proxy is running."""
            try:
                response = self.client.get(f"{self.proxy_url}/health")
                response.raise_for_status()
                return {
                    "status": "success",
                    "proxy_status": "running",
                    "url": self.proxy_url
                }
            except Exception as e:
                return {
                    "status": "error",
                    "proxy_status": "not reachable",
                    "error": str(e)
                }

    async def _control(self, device_id: str, method: str, params: Dict) -> Dict[str, Any]:
        """Send control command via proxy."""
        if ':' in device_id:
            device_id = device_id.split(':')[0]

        try:
            response = self.client.post(
                f"{self.proxy_url}/control/{device_id}",
                json={"method": method, "params": params}
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {"status": "error", "error": str(e), "device_id": device_id}

    def get_server(self):
        """Get the FastMCP server instance."""
        return self.mcp


def main():
    """Main entry point - runs both HTTP proxy and MCP server."""
    from .splash_simple import show_splash

    # Show the awesome splash screen
    show_splash()

    # Start HTTP proxy in background thread
    # Use daemon=False to keep it alive even if MCP exits
    proxy_thread = threading.Thread(target=run_http_proxy, daemon=False)
    proxy_thread.start()

    # Wait for proxy to fully initialize
    import time
    time.sleep(3)

    # Check if proxy is running with retries
    for attempt in range(3):
        try:
            response = httpx.get(f"http://localhost:{PROXY_PORT}/health", timeout=2)
            if response.status_code == 200:
                logger.info("HTTP proxy is running")
                break
        except Exception as e:
            if attempt == 2:
                logger.error(f"HTTP proxy failed to start after 3 attempts: {e}")
                sys.exit(1)
            else:
                logger.info(f"Waiting for HTTP proxy to start (attempt {attempt + 1}/3)...")
                time.sleep(1)

    # Create and run MCP server on main thread
    server = YeelightMCPServer()
    mcp_server = server.get_server()

    try:
        logger.info("Starting MCP server...")
        mcp_server.run()

        # If MCP server exits (e.g., no stdin in Claude Desktop),
        # keep the process alive for the HTTP proxy
        logger.info("MCP server completed, HTTP proxy continues running...")
        proxy_thread.join()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    except Exception as e:
        logger.error(f"MCP server error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()