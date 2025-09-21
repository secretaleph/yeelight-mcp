#!/usr/bin/env python
"""
HTTP Proxy for Yeelight MCP Server.

A clean FastAPI-based proxy that bridges between sandboxed MCP servers
and local network Yeelight devices. Unlike Flask, this properly handles
async operations and provides better performance.
"""

import asyncio
import logging
import sys
import os
from typing import Dict, Any, List, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
import uvicorn

from .yeelight_controller import YeelightController, YeelightDevice

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger(__name__)

# Global controller instance
controller = YeelightController()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events."""
    logger.info("Starting Yeelight HTTP proxy...")

    # Try initial discovery on startup
    try:
        devices = await controller.discover_devices(timeout=3)
        logger.info(f"Found {len(devices)} devices on startup")
    except Exception as e:
        logger.warning(f"Initial discovery failed: {e}")

    yield

    logger.info("Shutting down Yeelight HTTP proxy...")


# Create FastAPI app
app = FastAPI(
    title="Yeelight HTTP Proxy",
    description="Bridge between sandboxed MCP and local Yeelight devices",
    version="2.0.0",
    lifespan=lifespan
)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": "yeelight-proxy"}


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

        # Route to appropriate controller method
        if method == 'turn_on':
            result = await controller.turn_on(device_ip, **params)
        elif method == 'turn_off':
            result = await controller.turn_off(device_ip, **params)
        elif method == 'toggle':
            result = await controller.toggle(device_ip)
        elif method == 'set_brightness':
            result = await controller.set_brightness(
                device_ip,
                params['brightness'],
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
                device_ip,
                params['temperature'],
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

        # Return appropriate status code based on result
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


@app.get("/")
async def root():
    """Root endpoint with server info."""
    devices = controller.get_discovered_devices()
    return {
        "service": "Yeelight HTTP Proxy",
        "version": "2.0.0",
        "discovered_devices": len(devices),
        "endpoints": [
            "/health - Health check",
            "/discover - Discover devices",
            "/devices - List discovered devices",
            "/control/<ip> - Control a device"
        ]
    }


def main(host: str = "127.0.0.1", port: int = 8765, quiet: bool = False):
    """Run the HTTP proxy server."""
    if not quiet:
        print(f"Starting Yeelight HTTP Proxy on http://{host}:{port}")
        print("This proxy bridges between sandboxed MCP and local network")

    # Configure uvicorn logging
    log_config = uvicorn.config.LOGGING_CONFIG
    if quiet:
        log_config["loggers"]["uvicorn"]["level"] = "WARNING"
        log_config["loggers"]["uvicorn.error"]["level"] = "WARNING"
        log_config["loggers"]["uvicorn.access"]["handlers"] = []

    uvicorn.run(
        app,
        host=host,
        port=port,
        log_config=log_config,
        access_log=not quiet
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Yeelight HTTP Proxy")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8765, help="Port to bind to")
    parser.add_argument("--quiet", action="store_true", help="Suppress output")

    args = parser.parse_args()
    main(args.host, args.port, args.quiet)