#!/usr/bin/env python
"""
MCP Server for Yeelight Smart Lamps

This server provides an interface for controlling Yeelight smart lamps
through the Model Context Protocol (MCP).
"""

import json
import asyncio
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import yeelight
from fastmcp import FastMCP

@dataclass
class DeviceInfo:
    """Information about a discovered Yeelight device"""
    ip: str
    port: int
    capabilities: Dict[str, Any]
    model: str
    id: str
    name: str

class YeelightMCPServer:
    """MCP Server for Yeelight control"""

    def __init__(self):
        self.mcp = FastMCP("yeelight")
        self.devices: Dict[str, DeviceInfo] = {}
        self.bulb_connections: Dict[str, yeelight.Bulb] = {}
        self._setup_tools()
        self._setup_resources()

    def _setup_tools(self):
        """Register MCP tools for Yeelight control"""

        @self.mcp.tool()
        async def test_connection(device_id: str) -> Dict[str, Any]:
            """
            Test raw connection to a device

            Args:
                device_id: IP address to test

            Returns:
                Connection test results
            """
            import sys
            import socket
            import subprocess
            import os

            # Strip port if included
            if ':' in device_id:
                device_id = device_id.split(':')[0]

            results = {}

            # Get network info
            try:
                ifconfig = subprocess.run(['ifconfig'], capture_output=True, text=True, timeout=2)
                # Extract just the interface names and IPs
                lines = ifconfig.stdout.split('\n')
                interfaces = []
                for line in lines:
                    if 'inet ' in line and '127.0.0.1' not in line:
                        interfaces.append(line.strip())
                results['interfaces'] = interfaces[:3]  # First 3 non-loopback
            except Exception as e:
                results['interfaces'] = f'error: {e}'

            # Test ping
            try:
                result = subprocess.run(['ping', '-c', '1', '-t', '1', device_id],
                                      capture_output=True, text=True, timeout=2)
                results['ping'] = 'success' if result.returncode == 0 else 'failed'
            except Exception as e:
                results['ping'] = f'error: {e}'

            # Test socket connection
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(2)
                sock.connect((device_id, 55443))
                sock.close()
                results['socket'] = 'connected'
            except Exception as e:
                results['socket'] = f'failed: {e}'

            print(f"DEBUG: Network test for {device_id}: {results}", file=sys.stderr)
            return results

        @self.mcp.tool()
        async def discover_devices(timeout: int = 5) -> Dict[str, Any]:
            """
            Discover Yeelight devices on the local network

            Args:
                timeout: Discovery timeout in seconds

            Returns:
                Dictionary of discovered devices with their information
            """
            try:
                bulbs = yeelight.discover_bulbs(timeout=timeout)
                self.devices = {}

                for bulb in bulbs:
                    device_id = bulb.get('capabilities', {}).get('id', bulb['ip'])
                    self.devices[device_id] = DeviceInfo(
                        ip=bulb['ip'],
                        port=bulb['port'],
                        capabilities=bulb.get('capabilities', {}),
                        model=bulb.get('capabilities', {}).get('model', 'unknown'),
                        id=device_id,
                        name=bulb.get('capabilities', {}).get('name', f'Bulb_{device_id}')
                    )

                return {
                    "count": len(self.devices),
                    "devices": [
                        {
                            "id": d.id,
                            "name": d.name,
                            "ip": d.ip,
                            "model": d.model,
                            "capabilities": d.capabilities
                        }
                        for d in self.devices.values()
                    ]
                }
            except Exception as e:
                return {"error": str(e), "devices": []}

        @self.mcp.tool()
        async def turn_on(device_id: str, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """
            Turn on a Yeelight device

            Args:
                device_id: Device ID or IP address
                duration: Transition duration in milliseconds
                effect: Transition effect ('smooth' or 'sudden')

            Returns:
                Operation status
            """
            try:
                bulb = self._get_or_create_bulb(device_id)
                bulb.turn_on(effect=effect, duration=duration)
                return {"status": "success", "device_id": device_id, "action": "turned_on"}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def turn_off(device_id: str, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """
            Turn off a Yeelight device

            Args:
                device_id: Device ID or IP address
                duration: Transition duration in milliseconds
                effect: Transition effect ('smooth' or 'sudden')

            Returns:
                Operation status
            """
            try:
                bulb = self._get_or_create_bulb(device_id)
                bulb.turn_off(effect=effect, duration=duration)
                return {"status": "success", "device_id": device_id, "action": "turned_off"}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def toggle(device_id: str) -> Dict[str, Any]:
            """
            Toggle a Yeelight device on/off

            Args:
                device_id: Device ID or IP address

            Returns:
                Operation status
            """
            try:
                bulb = self._get_or_create_bulb(device_id)
                bulb.toggle()
                return {"status": "success", "device_id": device_id, "action": "toggled"}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def set_brightness(device_id: str, brightness: int, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """
            Set brightness of a Yeelight device

            Args:
                device_id: Device ID or IP address
                brightness: Brightness level (1-100)
                duration: Transition duration in milliseconds
                effect: Transition effect ('smooth' or 'sudden')

            Returns:
                Operation status
            """
            try:
                if not 1 <= brightness <= 100:
                    return {"status": "error", "device_id": device_id, "error": "Brightness must be between 1 and 100"}

                bulb = self._get_or_create_bulb(device_id)
                bulb.set_brightness(brightness, effect=effect, duration=duration)
                return {"status": "success", "device_id": device_id, "brightness": brightness}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def set_rgb(device_id: str, red: int, green: int, blue: int, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """
            Set RGB color of a Yeelight device

            Args:
                device_id: Device ID or IP address
                red: Red value (0-255)
                green: Green value (0-255)
                blue: Blue value (0-255)
                duration: Transition duration in milliseconds
                effect: Transition effect ('smooth' or 'sudden')

            Returns:
                Operation status
            """
            try:
                if not all(0 <= c <= 255 for c in [red, green, blue]):
                    return {"status": "error", "device_id": device_id, "error": "RGB values must be between 0 and 255"}

                bulb = self._get_or_create_bulb(device_id)
                bulb.set_rgb(red, green, blue, effect=effect, duration=duration)
                return {"status": "success", "device_id": device_id, "color": {"r": red, "g": green, "b": blue}}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def set_hsv(device_id: str, hue: int, saturation: int, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """
            Set HSV color of a Yeelight device

            Args:
                device_id: Device ID or IP address
                hue: Hue value (0-359)
                saturation: Saturation value (0-100)
                duration: Transition duration in milliseconds
                effect: Transition effect ('smooth' or 'sudden')

            Returns:
                Operation status
            """
            try:
                if not (0 <= hue <= 359):
                    return {"status": "error", "device_id": device_id, "error": "Hue must be between 0 and 359"}
                if not (0 <= saturation <= 100):
                    return {"status": "error", "device_id": device_id, "error": "Saturation must be between 0 and 100"}

                bulb = self._get_or_create_bulb(device_id)
                bulb.set_hsv(hue, saturation, effect=effect, duration=duration)
                return {"status": "success", "device_id": device_id, "color": {"hue": hue, "saturation": saturation}}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def set_color_temp(device_id: str, temperature: int, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
            """
            Set color temperature of a Yeelight device

            Args:
                device_id: Device ID or IP address
                temperature: Color temperature in Kelvin (1700-6500)
                duration: Transition duration in milliseconds
                effect: Transition effect ('smooth' or 'sudden')

            Returns:
                Operation status
            """
            try:
                if not (1700 <= temperature <= 6500):
                    return {"status": "error", "device_id": device_id, "error": "Temperature must be between 1700 and 6500 Kelvin"}

                bulb = self._get_or_create_bulb(device_id)
                bulb.set_color_temp(temperature, effect=effect, duration=duration)
                return {"status": "success", "device_id": device_id, "temperature": temperature}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def get_properties(device_id: str) -> Dict[str, Any]:
            """
            Get current properties of a Yeelight device

            Args:
                device_id: Device ID or IP address

            Returns:
                Device properties including power state, brightness, color, etc.
            """
            import sys
            import socket
            try:
                bulb = self._get_or_create_bulb(device_id)
                print(f"DEBUG: Attempting get_properties for {device_id}", file=sys.stderr)
                # Get all common properties
                prop_names = ['power', 'bright', 'ct', 'rgb', 'hue', 'sat', 'color_mode', 'name']
                props_list = bulb.get_properties(prop_names)
                # Convert list to dict
                props = {name: props_list[i] for i, name in enumerate(prop_names) if i < len(props_list)}
                print(f"DEBUG: Successfully got properties: {props}", file=sys.stderr)
                return {
                    "status": "success",
                    "device_id": device_id,
                    "properties": props
                }
            except socket.error as e:
                print(f"DEBUG: Socket error for {device_id}: {e} (errno: {e.errno})", file=sys.stderr)
                return {"status": "error", "device_id": device_id, "error": f"Socket error: {e}"}
            except Exception as e:
                print(f"DEBUG: General error for {device_id}: {type(e).__name__}: {e}", file=sys.stderr)
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def start_color_flow(device_id: str, flow_expression: List[Dict], count: int = 0) -> Dict[str, Any]:
            """
            Start a color flow sequence on a Yeelight device

            Args:
                device_id: Device ID or IP address
                flow_expression: List of flow transitions, each with duration, mode, value, and brightness
                count: Number of times to repeat (0 = infinite)

            Returns:
                Operation status
            """
            try:
                bulb = self._get_or_create_bulb(device_id)

                # Convert flow expression to Yeelight format
                flow = yeelight.Flow(
                    count=count,
                    transitions=[
                        yeelight.RGBTransition(
                            red=item.get('red', 255),
                            green=item.get('green', 255),
                            blue=item.get('blue', 255),
                            duration=item.get('duration', 1000),
                            brightness=item.get('brightness', 100)
                        ) if item.get('mode') == 'rgb' else
                        yeelight.TemperatureTransition(
                            degrees=item.get('temperature', 3500),
                            duration=item.get('duration', 1000),
                            brightness=item.get('brightness', 100)
                        ) if item.get('mode') == 'temperature' else
                        yeelight.SleepTransition(duration=item.get('duration', 1000))
                        for item in flow_expression
                    ]
                )

                bulb.start_flow(flow)
                return {"status": "success", "device_id": device_id, "action": "color_flow_started"}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def stop_color_flow(device_id: str) -> Dict[str, Any]:
            """
            Stop the current color flow on a Yeelight device

            Args:
                device_id: Device ID or IP address

            Returns:
                Operation status
            """
            try:
                bulb = self._get_or_create_bulb(device_id)
                bulb.stop_flow()
                return {"status": "success", "device_id": device_id, "action": "color_flow_stopped"}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def set_scene_color(device_id: str, red: int, green: int, blue: int, brightness: int) -> Dict[str, Any]:
            """
            Set a color scene on a Yeelight device

            Args:
                device_id: Device ID or IP address
                red: Red value (0-255)
                green: Green value (0-255)
                blue: Blue value (0-255)
                brightness: Brightness (1-100)

            Returns:
                Operation status
            """
            try:
                bulb = self._get_or_create_bulb(device_id)
                from yeelight import SceneClass
                bulb.set_scene(SceneClass.COLOR, red, green, blue, brightness)
                return {"status": "success", "device_id": device_id, "scene": "color"}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def set_scene_hsv(device_id: str, hue: int, saturation: int, brightness: int) -> Dict[str, Any]:
            """
            Set an HSV scene on a Yeelight device

            Args:
                device_id: Device ID or IP address
                hue: Hue value (0-359)
                saturation: Saturation (0-100)
                brightness: Brightness (1-100)

            Returns:
                Operation status
            """
            try:
                bulb = self._get_or_create_bulb(device_id)
                from yeelight import SceneClass
                bulb.set_scene(SceneClass.HSV, hue, saturation, brightness)
                return {"status": "success", "device_id": device_id, "scene": "hsv"}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def set_scene_ct(device_id: str, degrees: int, brightness: int) -> Dict[str, Any]:
            """
            Set a color temperature scene on a Yeelight device

            Args:
                device_id: Device ID or IP address
                degrees: Color temperature in Kelvin (1700-6500)
                brightness: Brightness (1-100)

            Returns:
                Operation status
            """
            try:
                bulb = self._get_or_create_bulb(device_id)
                from yeelight import SceneClass
                bulb.set_scene(SceneClass.CT, degrees, brightness)
                return {"status": "success", "device_id": device_id, "scene": "ct"}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

        @self.mcp.tool()
        async def set_scene_auto_delay_off(device_id: str, brightness: int, minutes: int) -> Dict[str, Any]:
            """
            Set an auto-delay-off scene on a Yeelight device

            Args:
                device_id: Device ID or IP address
                brightness: Brightness (1-100)
                minutes: Minutes to wait before turning off

            Returns:
                Operation status
            """
            try:
                bulb = self._get_or_create_bulb(device_id)
                from yeelight import SceneClass
                bulb.set_scene(SceneClass.AUTO_DELAY_OFF, brightness, minutes)
                return {"status": "success", "device_id": device_id, "scene": "auto_delay_off"}
            except Exception as e:
                return {"status": "error", "device_id": device_id, "error": str(e)}

    def _setup_resources(self):
        """Register MCP resources for device information"""

        @self.mcp.resource("devices://list")
        async def list_devices() -> str:
            """List all discovered Yeelight devices"""
            if not self.devices:
                return json.dumps({
                    "message": "No devices discovered. Use 'discover_devices' tool first.",
                    "devices": []
                })

            device_list = []
            for device in self.devices.values():
                device_list.append({
                    "id": device.id,
                    "name": device.name,
                    "ip": device.ip,
                    "model": device.model,
                    "port": device.port
                })

            return json.dumps({
                "count": len(device_list),
                "devices": device_list
            })

        @self.mcp.resource("device://{device_id}/status")
        async def device_status(device_id: str) -> str:
            """Get status of a specific device"""
            try:
                bulb = self._get_or_create_bulb(device_id)
                props = bulb.get_properties()
                return json.dumps({
                    "device_id": device_id,
                    "status": "connected",
                    "properties": props
                })
            except Exception as e:
                return json.dumps({
                    "device_id": device_id,
                    "status": "error",
                    "error": str(e)
                })

    def _get_or_create_bulb(self, device_id: str) -> yeelight.Bulb:
        """Get or create a bulb connection"""
        import sys
        # Strip port if included
        if ':' in device_id:
            clean_id = device_id.split(':')[0]
            print(f"DEBUG: Stripped port from {device_id} to {clean_id}", file=sys.stderr)
            device_id = clean_id

        if device_id in self.bulb_connections:
            print(f"DEBUG: Reusing connection for {device_id}", file=sys.stderr)
            return self.bulb_connections[device_id]

        # Check if it's an IP address
        if '.' in device_id:
            print(f"DEBUG: Creating new bulb connection to {device_id}", file=sys.stderr)
            bulb = yeelight.Bulb(device_id)
            self.bulb_connections[device_id] = bulb
            return bulb

        # Look up device by ID
        if device_id in self.devices:
            device = self.devices[device_id]
            bulb = yeelight.Bulb(device.ip)
            self.bulb_connections[device_id] = bulb
            return bulb

        raise ValueError(f"Device {device_id} not found. Please run discover_devices first or provide an IP address.")

    def get_server(self):
        """Get the FastMCP server instance"""
        return self.mcp

def main():
    """Main entry point for the MCP server"""
    from .splash_simple import show_splash

    # Show the cool splash screen
    show_splash()

    server = YeelightMCPServer()
    mcp_server = server.get_server()
    mcp_server.run()

if __name__ == "__main__":
    main()