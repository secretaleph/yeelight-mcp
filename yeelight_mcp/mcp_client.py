#!/usr/bin/env python
"""
MCP server for Claude Desktop that connects to standalone HTTP proxy.
This doesn't access the network directly - just talks to localhost:8766.
Shows the beautiful FastMCP splash screen when run!
"""

from fastmcp import FastMCP
import httpx
from typing import Dict, Any

# Create FastMCP server with epic branding
mcp = FastMCP("yeelight")

# Connect to the HTTP proxy running independently
PROXY_URL = "http://localhost:8766"
client = httpx.Client(timeout=10.0)

@mcp.tool()
async def discover_devices(timeout: int = 5) -> Dict[str, Any]:
    """Discover Yeelight devices via proxy."""
    try:
        response = client.get(f"{PROXY_URL}/discover", params={"timeout": timeout})
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def turn_on(device_id: str) -> Dict[str, Any]:
    """Turn on a Yeelight device via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "turn_on", "params": {}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def turn_off(device_id: str) -> Dict[str, Any]:
    """Turn off a Yeelight device via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "turn_off", "params": {}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def toggle(device_id: str) -> Dict[str, Any]:
    """Toggle a Yeelight device via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "toggle", "params": {}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def set_brightness(device_id: str, brightness: int) -> Dict[str, Any]:
    """Set brightness via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "set_brightness", "params": {"brightness": brightness}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def set_rgb(device_id: str, red: int, green: int, blue: int) -> Dict[str, Any]:
    """Set RGB color via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "set_rgb", "params": {"red": red, "green": green, "blue": blue}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def set_color_temp(device_id: str, temperature: int) -> Dict[str, Any]:
    """Set color temperature via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "set_color_temp", "params": {"temperature": temperature}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def get_properties(device_id: str) -> Dict[str, Any]:
    """Get device properties via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "get_properties", "params": {}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def set_hsv(device_id: str, hue: int, saturation: int) -> Dict[str, Any]:
    """Set HSV color via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "set_hsv", "params": {"hue": hue, "saturation": saturation}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def start_color_flow(device_id: str, flow_expression: list, count: int = 0) -> Dict[str, Any]:
    """Start color flow animation via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "start_color_flow", "params": {"flow_expression": flow_expression, "count": count}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def stop_color_flow(device_id: str) -> Dict[str, Any]:
    """Stop color flow animation via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "stop_color_flow", "params": {}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def set_scene_color(device_id: str, red: int, green: int, blue: int, brightness: int) -> Dict[str, Any]:
    """Set color scene via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "set_scene_color", "params": {"red": red, "green": green, "blue": blue, "brightness": brightness}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def set_scene_hsv(device_id: str, hue: int, saturation: int, brightness: int) -> Dict[str, Any]:
    """Set HSV scene via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "set_scene_hsv", "params": {"hue": hue, "saturation": saturation, "brightness": brightness}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def set_scene_ct(device_id: str, degrees: int, brightness: int) -> Dict[str, Any]:
    """Set color temperature scene via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "set_scene_ct", "params": {"degrees": degrees, "brightness": brightness}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def set_scene_auto_delay_off(device_id: str, brightness: int, minutes: int) -> Dict[str, Any]:
    """Set auto-delay-off scene via proxy."""
    try:
        response = client.post(
            f"{PROXY_URL}/control/{device_id}",
            json={"method": "set_scene_auto_delay_off", "params": {"brightness": brightness, "minutes": minutes}}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
async def check_proxy() -> Dict[str, Any]:
    """Check if HTTP proxy is running with detailed info."""
    result = {
        "proxy_url": PROXY_URL,
        "proxy_status": "unknown",
        "devices": []
    }

    try:
        # Check health
        response = client.get(f"{PROXY_URL}/health")
        response.raise_for_status()
        result["proxy_status"] = "running"

        # Get devices
        try:
            devices_response = client.get(f"{PROXY_URL}/devices")
            if devices_response.status_code == 200:
                data = devices_response.json()
                result["devices"] = data.get("devices", [])
                result["devices_count"] = len(result["devices"])
        except:
            pass

        result["status"] = "success"

        if result["devices"]:
            result["message"] = f"Proxy running with {len(result['devices'])} device(s)"
        else:
            result["message"] = "Proxy running but no devices found. Use discover_devices."

    except Exception as e:
        result["status"] = "error"
        result["proxy_status"] = "not reachable"
        result["error"] = str(e)
        result["message"] = f"Cannot reach proxy at {PROXY_URL}. Is standalone_http.py running?"

    return result

def main():
    mcp.run()

if __name__ == "__main__":
    main()