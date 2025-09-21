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
import signal
import sys
import threading
from typing import Dict, Any, List, Optional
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

# Shared controller instance used by both HTTP and MCP
controller = YeelightController()

# HTTP proxy port
PROXY_PORT = 8766

# Global server instance for shutdown
http_server: Optional[uvicorn.Server] = None
shutdown_event = threading.Event()


# ============================================================================
# HTTP Proxy Server (runs in background thread)
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events for HTTP server."""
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
    try:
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
    devices = controller.get_discovered_devices()
    return {
        "status": "success",
        "devices": [device.to_dict() for device in devices]
    }


@app.post("/control/{device_ip}")
async def control_device(device_ip: str, request: Request):
    """Control a Yeelight device."""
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
        import traceback
        logger.error(f"Control error for {device_ip}: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "error": str(e), "device_id": device_ip}
        )


async def shutdown_http_server():
    """Shutdown the HTTP server gracefully."""
    if http_server:
        await http_server.shutdown()


def run_http_proxy():
    """Run the HTTP proxy server in a thread."""
    global http_server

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
    http_server = uvicorn.Server(config)

    # Run server with shutdown handling
    async def serve_with_shutdown():
        serve_task = asyncio.create_task(http_server.serve())

        # Wait for either server to finish or shutdown event
        while not shutdown_event.is_set():
            await asyncio.sleep(0.5)

        # Shutdown the server
        logger.info("HTTP proxy received shutdown signal")
        http_server.should_exit = True
        await http_server.shutdown()

        # Cancel the serve task if still running
        if not serve_task.done():
            serve_task.cancel()
            try:
                await serve_task
            except asyncio.CancelledError:
                pass

    try:
        loop.run_until_complete(serve_with_shutdown())
    except Exception as e:
        logger.error(f"HTTP proxy error: {e}")
    finally:
        # Cancel all remaining tasks
        pending = asyncio.all_tasks(loop)
        for task in pending:
            task.cancel()

        # Wait for all tasks to complete
        if pending:
            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))

        loop.close()
        logger.info("HTTP proxy thread exited cleanly")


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
            """Check HTTP proxy status and discovered devices."""
            result = {
                "proxy_url": self.proxy_url,
                "proxy_status": "unknown",
                "devices": [],
                "endpoints": []
            }

            try:
                # Check proxy health
                health_response = self.client.get(f"{self.proxy_url}/health")
                health_response.raise_for_status()
                result["proxy_status"] = "running"

                # Get available endpoints
                try:
                    endpoints_response = self.client.get(f"{self.proxy_url}/")
                    if endpoints_response.status_code == 200:
                        data = endpoints_response.json()
                        result["endpoints"] = list(data.get("endpoints", {}).keys())
                except:
                    pass

                # Get discovered devices
                try:
                    devices_response = self.client.get(f"{self.proxy_url}/devices")
                    if devices_response.status_code == 200:
                        data = devices_response.json()
                        devices = data.get("devices", [])
                        result["devices"] = [
                            {
                                "ip": d.get("ip"),
                                "name": d.get("name") or "Unknown",
                                "model": d.get("model", "Unknown"),
                                "power": d.get("power", "unknown")
                            }
                            for d in devices
                        ]
                        result["devices_count"] = len(devices)
                except:
                    pass

                result["status"] = "success"

                # Format message
                if result["devices"]:
                    result["message"] = f"Proxy running at {self.proxy_url} with {len(result['devices'])} device(s) discovered"
                else:
                    result["message"] = f"Proxy running at {self.proxy_url} but no devices found. Try discover_devices tool."

            except Exception as e:
                result["status"] = "error"
                result["proxy_status"] = "not reachable"
                result["error"] = str(e)
                result["message"] = f"Cannot reach proxy at {self.proxy_url}: {e}"

            return result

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

    def cleanup(self):
        """Clean up resources."""
        try:
            self.client.close()
            logger.info("MCP server cleaned up resources")
        except Exception as e:
            logger.error(f"Error during MCP cleanup: {e}")


def shutdown_handler(signum, frame):
    """Handle shutdown signals gracefully."""
    logger.info(f"Received signal {signum}, initiating graceful shutdown...")
    shutdown_event.set()

    # Don't try to shutdown here - just set the flag
    # The main thread will handle cleanup


def main():
    """Main entry point - runs both HTTP proxy and MCP server."""
    from .splash_simple import show_splash

    # Show the awesome splash screen
    show_splash()

    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, shutdown_handler)
    signal.signal(signal.SIGTERM, shutdown_handler)

    # Start HTTP proxy in background thread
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

    # Create MCP server
    server = YeelightMCPServer()
    mcp_server = server.get_server()

    mcp_thread = None

    try:
        # Always try to run MCP server alongside HTTP
        logger.info("Starting MCP server in thread...")

        def run_mcp():
            """Run MCP server in thread."""
            try:
                logger.info("MCP server thread started")
                mcp_server.run()
                logger.info("MCP server thread completed")
            except Exception as e:
                if not shutdown_event.is_set():
                    logger.error(f"MCP server thread error: {e}")
            finally:
                # Signal shutdown if MCP exits unexpectedly
                if not shutdown_event.is_set():
                    shutdown_event.set()

        # Use daemon thread - it will be killed on main thread exit
        mcp_thread = threading.Thread(target=run_mcp, daemon=True)
        mcp_thread.start()

        # Main loop - just wait for shutdown
        logger.info("Server running, press Ctrl+C to stop...")
        while not shutdown_event.is_set():
            time.sleep(0.5)

    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt, shutting down gracefully...")
        shutdown_event.set()
    except Exception as e:
        logger.error(f"MCP server error: {e}")
        shutdown_event.set()
    finally:
        # Cleanup
        logger.info("Cleaning up resources...")
        server.cleanup()

        # Signal HTTP proxy to shutdown
        shutdown_event.set()

        # Wait for proxy thread to finish
        if proxy_thread.is_alive():
            logger.info("Waiting for HTTP proxy to stop...")
            proxy_thread.join(timeout=3)
            if proxy_thread.is_alive():
                logger.warning("HTTP proxy thread did not stop cleanly")

        logger.info("Shutdown complete")

        # Force exit to avoid stdin lock issues with daemon threads
        import os
        os._exit(0)


if __name__ == "__main__":
    main()