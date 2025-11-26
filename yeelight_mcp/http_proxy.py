#!/usr/bin/env python
"""
HTTP proxy server for Yeelight devices.
Runs independently to provide network access for the sandboxed MCP client.
"""

import asyncio
from typing import Dict, Any
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from yeelight_mcp.yeelight_controller import YeelightController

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
async def discover_devices(timeout: int = 5, interface: str = None):
    """
    Discover Yeelight devices on the network.

    Args:
        timeout: Discovery timeout in seconds (default: 5)
        interface: Network interface name (e.g., 'wlan0'). If not specified, auto-detects hotspot interface.
    """
    try:
        devices = await controller.discover_devices(timeout=timeout, interface=interface)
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

def main():
    """Run the HTTP proxy server."""
    uvicorn.run(app, host="0.0.0.0", port=8766, log_level="info")

if __name__ == "__main__":
    main()