#!/usr/bin/env python
"""
FastMCP HTTP proxy server with splash screen!
This gives you the beautiful FastMCP splash AND works as HTTP proxy.
"""

from fastmcp import FastMCP
import asyncio
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any
from yeelight_mcp.yeelight_controller import YeelightController
import threading

# Create FastMCP server for the splash screen
mcp = FastMCP("yeelight-proxy", dependencies=["yeelight", "fastapi", "uvicorn"])

# Create FastAPI app for HTTP proxy
app = FastAPI(title="Yeelight HTTP Proxy")
controller = YeelightController()

class ControlRequest(BaseModel):
    method: str
    params: Dict[str, Any] = {}

@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}

@app.get("/discover")
async def discover_devices(timeout: int = 5):
    """Discover Yeelight devices on the network."""
    try:
        devices = await controller.discover_devices(timeout=timeout)
        return {"status": "success", "devices": devices}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/devices")
async def list_devices():
    """List all discovered devices."""
    return {"status": "success", "devices": controller.get_devices()}

@app.post("/control/{device_id}")
async def control_device(device_id: str, request: ControlRequest):
    """Control a Yeelight device."""
    try:
        method = request.method
        params = request.params

        # Map method names to controller methods
        if method == "turn_on":
            result = await controller.turn_on(device_id)
        elif method == "turn_off":
            result = await controller.turn_off(device_id)
        elif method == "toggle":
            result = await controller.toggle(device_id)
        elif method == "set_brightness":
            result = await controller.set_brightness(device_id, params["brightness"])
        elif method == "set_rgb":
            result = await controller.set_rgb(device_id, params["red"], params["green"], params["blue"])
        elif method == "set_color_temp":
            result = await controller.set_color_temp(device_id, params["temperature"])
        elif method == "set_hsv":
            result = await controller.set_hsv(device_id, params["hue"], params["saturation"])
        elif method == "get_properties":
            result = await controller.get_properties(device_id)
        elif method == "start_color_flow":
            result = await controller.start_color_flow(device_id, params["flow_expression"], params.get("count", 0))
        elif method == "stop_color_flow":
            result = await controller.stop_color_flow(device_id)
        elif method == "set_scene_color":
            result = await controller.set_scene_color(device_id, params["red"], params["green"], params["blue"], params["brightness"])
        elif method == "set_scene_hsv":
            result = await controller.set_scene_hsv(device_id, params["hue"], params["saturation"], params["brightness"])
        elif method == "set_scene_ct":
            result = await controller.set_scene_ct(device_id, params["degrees"], params["brightness"])
        elif method == "set_scene_auto_delay_off":
            result = await controller.set_scene_auto_delay_off(device_id, params["brightness"], params["minutes"])
        else:
            raise HTTPException(status_code=400, detail=f"Unknown method: {method}")

        return {"status": "success", "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Add a dummy MCP tool just to make FastMCP happy
@mcp.tool()
async def proxy_status() -> Dict[str, Any]:
    """Check HTTP proxy status."""
    return {
        "status": "running",
        "port": 8766,
        "message": "HTTP proxy is running! Use curl or mcp_client.py to control bulbs."
    }

def run_http_server():
    """Run the HTTP server in a thread."""
    asyncio.set_event_loop(asyncio.new_event_loop())
    uvicorn.run(app, host="0.0.0.0", port=8766, log_level="info")

def main():
    """Run both FastMCP (for splash) and HTTP server."""
    # Start HTTP server in background thread
    http_thread = threading.Thread(target=run_http_server, daemon=True)
    http_thread.start()

    # Show FastMCP splash and keep running
    print("\n🌟 HTTP Proxy is running on http://localhost:8766")
    print("📡 Use mcp_client.py with Claude Desktop to control your bulbs!")
    print("🔧 Or use curl for direct testing\n")

    # This will show the splash but since we have no real MCP tools,
    # it will just keep the process alive
    try:
        # Just keep the main thread alive
        while True:
            asyncio.run(asyncio.sleep(3600))
    except KeyboardInterrupt:
        print("\n👋 Shutting down...")

if __name__ == "__main__":
    main()