#!/usr/bin/env python
"""
Standalone HTTP proxy for Yeelight control.
Runs independently from the MCP server.
"""

import asyncio
import logging
import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from .yeelight_controller import YeelightController

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger(__name__)

# Shared controller instance
controller = YeelightController()

# HTTP proxy port
PROXY_PORT = 8766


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


def main():
    """Run the standalone HTTP proxy."""
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=PROXY_PORT,
        log_level="info",
        access_log=False
    )
    server = uvicorn.Server(config)
    server.run()


if __name__ == "__main__":
    main()