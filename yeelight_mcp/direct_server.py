#!/usr/bin/env python
"""
Direct FastMCP server with actual Yeelight control.
Run this standalone for testing with the beautiful splash screen!
Note: Won't work in Claude Desktop due to sandbox network restrictions.
"""

from fastmcp import FastMCP
from typing import Dict, Any
import yeelight
import asyncio

mcp = FastMCP("yeelight-direct")

def get_bulb(ip: str) -> yeelight.Bulb:
    """Get a bulb connection."""
    if ':' in ip:
        ip = ip.split(':')[0]
    return yeelight.Bulb(ip)

@mcp.tool()
async def discover_devices(timeout: int = 5) -> Dict[str, Any]:
    """Discover Yeelight devices on the network."""
    try:
        loop = asyncio.get_event_loop()
        bulbs = await loop.run_in_executor(None, yeelight.discover_bulbs, timeout)
        return {
            "status": "success",
            "bulbs": [
                {
                    "ip": b['ip'],
                    "port": b.get('port', 55443),
                    "model": b.get('capabilities', {}).get('model', 'Unknown'),
                    "name": b.get('capabilities', {}).get('name', ''),
                    "power": b.get('capabilities', {}).get('power', 'unknown')
                }
                for b in bulbs
            ]
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def turn_on(device_id: str) -> Dict[str, Any]:
    """Turn on a Yeelight device."""
    try:
        loop = asyncio.get_event_loop()
        bulb = get_bulb(device_id)
        await loop.run_in_executor(None, bulb.turn_on)
        return {"status": "success", "action": "turn_on", "device": device_id}
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def turn_off(device_id: str) -> Dict[str, Any]:
    """Turn off a Yeelight device."""
    try:
        loop = asyncio.get_event_loop()
        bulb = get_bulb(device_id)
        await loop.run_in_executor(None, bulb.turn_off)
        return {"status": "success", "action": "turn_off", "device": device_id}
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def toggle(device_id: str) -> Dict[str, Any]:
    """Toggle a Yeelight device."""
    try:
        loop = asyncio.get_event_loop()
        bulb = get_bulb(device_id)
        await loop.run_in_executor(None, bulb.toggle)
        return {"status": "success", "action": "toggle", "device": device_id}
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def set_brightness(device_id: str, brightness: int) -> Dict[str, Any]:
    """Set brightness of a Yeelight device (1-100)."""
    try:
        if not 1 <= brightness <= 100:
            return {"status": "error", "error": "Brightness must be 1-100"}
        loop = asyncio.get_event_loop()
        bulb = get_bulb(device_id)
        await loop.run_in_executor(None, bulb.set_brightness, brightness)
        return {"status": "success", "brightness": brightness, "device": device_id}
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def set_rgb(device_id: str, red: int, green: int, blue: int) -> Dict[str, Any]:
    """Set RGB color of a Yeelight device."""
    try:
        if not all(0 <= c <= 255 for c in [red, green, blue]):
            return {"status": "error", "error": "RGB values must be 0-255"}
        loop = asyncio.get_event_loop()
        bulb = get_bulb(device_id)
        await loop.run_in_executor(None, bulb.set_rgb, red, green, blue)
        return {"status": "success", "rgb": [red, green, blue], "device": device_id}
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def set_color_temp(device_id: str, temperature: int) -> Dict[str, Any]:
    """Set color temperature (1700-6500K)."""
    try:
        if not 1700 <= temperature <= 6500:
            return {"status": "error", "error": "Temperature must be 1700-6500K"}
        loop = asyncio.get_event_loop()
        bulb = get_bulb(device_id)
        await loop.run_in_executor(None, bulb.set_color_temp, temperature)
        return {"status": "success", "temperature": temperature, "device": device_id}
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def rainbow_flow(device_id: str, duration: int = 10) -> Dict[str, Any]:
    """Start a rainbow color flow animation."""
    try:
        loop = asyncio.get_event_loop()
        bulb = get_bulb(device_id)

        # Rainbow flow: Red -> Orange -> Yellow -> Green -> Blue -> Purple -> back to Red
        flow = [
            [500, 1, 16711680, 100],  # Red
            [500, 1, 16744448, 100],  # Orange
            [500, 1, 16776960, 100],  # Yellow
            [500, 1, 65280, 100],     # Green
            [500, 1, 255, 100],       # Blue
            [500, 1, 16711935, 100],  # Purple
        ]

        await loop.run_in_executor(None, bulb.start_flow, yeelight.Flow(count=0, transitions=flow * (duration // 3)))
        return {"status": "success", "action": "rainbow_flow", "device": device_id}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def main():
    """Run the server with the epic splash screen!"""
    mcp.run()

if __name__ == "__main__":
    main()