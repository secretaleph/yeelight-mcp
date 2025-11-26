#!/usr/bin/env python
"""
Yeelight Controller - Device control logic separated from transport layer.

This module handles all Yeelight-specific operations, providing a clean
interface for the HTTP proxy to use without mixing concerns.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Tuple
import yeelight
from dataclasses import dataclass, asdict
import socket
import netifaces

logger = logging.getLogger(__name__)


def detect_hotspot_interface() -> Optional[str]:
    """
    Auto-detect the hotspot interface by finding interfaces with IPs like 192.168.x.1.
    These are typically hotspot/AP interfaces.
    """
    for iface in netifaces.interfaces():
        addrs = netifaces.ifaddresses(iface)
        if netifaces.AF_INET in addrs:
            for addr_info in addrs[netifaces.AF_INET]:
                ip = addr_info.get('addr', '')
                # Look for typical hotspot IPs (192.168.x.1, 10.x.x.1, etc.)
                if ip.endswith('.1') and (ip.startswith('192.168.') or ip.startswith('10.')):
                    # Skip docker and bridge interfaces
                    if not iface.startswith(('docker', 'br-', 'virbr', 'veth')):
                        logger.info(f"Detected hotspot interface: {iface} ({ip})")
                        return iface
    return None


@dataclass
class YeelightDevice:
    """Represents a discovered Yeelight device."""
    ip: str
    port: int
    name: Optional[str] = None
    model: Optional[str] = None
    power: Optional[str] = None
    bright: Optional[int] = None
    color_mode: Optional[int] = None
    ct: Optional[int] = None
    rgb: Optional[int] = None
    hue: Optional[int] = None
    sat: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {k: v for k, v in asdict(self).items() if v is not None}


class YeelightController:
    """Controller for Yeelight device operations."""

    def __init__(self):
        self.discovered_devices: Dict[str, YeelightDevice] = {}
        self._discovery_lock = None  # Will be created on first use

    def get_devices(self) -> List[Dict[str, Any]]:
        """Get list of discovered devices."""
        return [asdict(device) for device in self.discovered_devices.values()]

    async def discover_devices(self, timeout: int = 5, interface: Optional[str] = None) -> List[YeelightDevice]:
        """
        Discover Yeelight devices on the network.

        Args:
            timeout: Discovery timeout in seconds
            interface: Network interface to use (e.g., 'wlan0'). If None, auto-detects hotspot interface.
        """
        # Create lock on first use (when we have an event loop)
        if self._discovery_lock is None:
            self._discovery_lock = asyncio.Lock()

        async with self._discovery_lock:
            try:
                # Auto-detect interface if not specified
                if interface is None:
                    interface = detect_hotspot_interface()
                    if interface:
                        logger.info(f"Auto-detected interface: {interface}")
                    else:
                        logger.warning("Could not auto-detect hotspot interface, using default")

                # Run synchronous discovery in executor
                loop = asyncio.get_running_loop()
                bulbs = await loop.run_in_executor(
                    None, lambda: yeelight.discover_bulbs(timeout, interface=interface or False)
                )

                devices = []
                for bulb_info in bulbs:
                    ip = bulb_info['ip']
                    port = bulb_info.get('port', 55443)

                    device = YeelightDevice(
                        ip=ip,
                        port=port,
                        name=bulb_info.get('capabilities', {}).get('name'),
                        model=bulb_info.get('capabilities', {}).get('model'),
                        power=bulb_info.get('capabilities', {}).get('power'),
                        bright=self._safe_int(bulb_info.get('capabilities', {}).get('bright')),
                        color_mode=self._safe_int(bulb_info.get('capabilities', {}).get('color_mode')),
                        ct=self._safe_int(bulb_info.get('capabilities', {}).get('ct')),
                        rgb=self._safe_int(bulb_info.get('capabilities', {}).get('rgb')),
                        hue=self._safe_int(bulb_info.get('capabilities', {}).get('hue')),
                        sat=self._safe_int(bulb_info.get('capabilities', {}).get('sat'))
                    )

                    devices.append(device)
                    self.discovered_devices[ip] = device

                    logger.info(f"Discovered: {device.name or 'Unknown'} at {ip}:{port}")

                return devices

            except Exception as e:
                logger.error(f"Discovery failed: {e}")
                return []

    async def get_bulb_connection(self, device_id: str) -> yeelight.Bulb:
        """Create a fresh bulb connection - W3 closes connections frequently."""
        # Strip port if included
        if ':' in device_id:
            device_id = device_id.split(':')[0]

        # Create fresh connection (don't cache for W3)
        return yeelight.Bulb(device_id)

    async def turn_on(self, device_id: str, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
        """Turn on a Yeelight device."""
        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            # Run synchronous yeelight method in executor
            await loop.run_in_executor(
                None, lambda: bulb.turn_on(effect=effect, duration=duration)
            )
            return {"status": "success", "action": "turn_on", "device": device_id}
        except Exception as e:
            logger.error(f"Failed to turn on {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def turn_off(self, device_id: str, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
        """Turn off a Yeelight device."""
        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            # Run synchronous yeelight method in executor
            await loop.run_in_executor(
                None, lambda: bulb.turn_off(effect=effect, duration=duration)
            )
            return {"status": "success", "action": "turn_off", "device": device_id}
        except Exception as e:
            logger.error(f"Failed to turn off {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def toggle(self, device_id: str) -> Dict[str, Any]:
        """Toggle a Yeelight device on/off."""
        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            # Run synchronous yeelight method in executor
            await loop.run_in_executor(None, bulb.toggle)
            return {"status": "success", "action": "toggle", "device": device_id}
        except Exception as e:
            logger.error(f"Failed to toggle {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def set_brightness(self, device_id: str, brightness: int,
                            duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
        """Set brightness of a Yeelight device (1-100)."""
        if not 1 <= brightness <= 100:
            return {"status": "error", "error": "Brightness must be between 1 and 100"}

        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            # Run synchronous yeelight method in executor
            await loop.run_in_executor(
                None, lambda: bulb.set_brightness(brightness, effect=effect, duration=duration)
            )
            return {"status": "success", "action": "set_brightness",
                   "brightness": brightness, "device": device_id}
        except Exception as e:
            logger.error(f"Failed to set brightness for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def set_rgb(self, device_id: str, red: int, green: int, blue: int,
                     duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
        """Set RGB color of a Yeelight device."""
        if not all(0 <= c <= 255 for c in [red, green, blue]):
            return {"status": "error", "error": "RGB values must be between 0 and 255"}

        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            await loop.run_in_executor(
                None, lambda: bulb.set_rgb(red, green, blue, effect=effect, duration=duration)
            )
            return {"status": "success", "action": "set_rgb",
                   "rgb": [red, green, blue], "device": device_id}
        except Exception as e:
            logger.error(f"Failed to set RGB for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def set_color_temp(self, device_id: str, temperature: int,
                            duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
        """Set color temperature of a Yeelight device (1700-6500K)."""
        if not 1700 <= temperature <= 6500:
            return {"status": "error", "error": "Temperature must be between 1700 and 6500 Kelvin"}

        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            await loop.run_in_executor(
                None, lambda: bulb.set_color_temp(temperature, effect=effect, duration=duration)
            )
            return {"status": "success", "action": "set_color_temp",
                   "temperature": temperature, "device": device_id}
        except Exception as e:
            logger.error(f"Failed to set color temp for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def set_hsv(self, device_id: str, hue: int, saturation: int,
                     duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
        """Set HSV color of a Yeelight device."""
        if not (0 <= hue <= 360 and 0 <= saturation <= 100):
            return {"status": "error", "error": "Hue must be 0-360, saturation 0-100"}

        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            await loop.run_in_executor(
                None, lambda: bulb.set_hsv(hue, saturation, effect=effect, duration=duration)
            )
            return {"status": "success", "action": "set_hsv",
                   "hsv": [hue, saturation], "device": device_id}
        except Exception as e:
            logger.error(f"Failed to set HSV for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def get_properties(self, device_id: str) -> Dict[str, Any]:
        """Get current properties of a Yeelight device."""
        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)

            # Get all properties we care about
            prop_names = ['power', 'bright', 'ct', 'rgb', 'hue', 'sat', 'color_mode', 'name']
            props_list = await loop.run_in_executor(None, bulb.get_properties, prop_names)

            # Convert list to dict
            props_dict = {name: props_list[i] for i, name in enumerate(prop_names) if i < len(props_list)}

            return {"status": "success", "properties": props_dict, "device": device_id}
        except Exception as e:
            logger.error(f"Failed to get properties for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def start_color_flow(self, device_id: str, flow_expression: List[Dict], count: int = 0) -> Dict[str, Any]:
        """
        Start a color flow sequence on a Yeelight device.

        Args:
            device_id: Device IP address
            flow_expression: List of flow transitions
            count: Number of times to repeat (0 = infinite)
        """
        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)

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

            await loop.run_in_executor(None, bulb.start_flow, flow)
            return {"status": "success", "action": "start_color_flow", "device": device_id}
        except Exception as e:
            logger.error(f"Failed to start color flow for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def stop_color_flow(self, device_id: str) -> Dict[str, Any]:
        """Stop the current color flow on a Yeelight device."""
        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            await loop.run_in_executor(None, bulb.stop_flow)
            return {"status": "success", "action": "stop_color_flow", "device": device_id}
        except Exception as e:
            logger.error(f"Failed to stop color flow for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def set_scene_color(self, device_id: str, red: int, green: int, blue: int, brightness: int) -> Dict[str, Any]:
        """Set a color scene on a Yeelight device."""
        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            from yeelight import SceneClass

            await loop.run_in_executor(
                None,
                lambda: bulb.set_scene(SceneClass.COLOR, red, green, blue, brightness)
            )
            return {"status": "success", "action": "set_scene_color", "device": device_id}
        except Exception as e:
            logger.error(f"Failed to set color scene for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def set_scene_hsv(self, device_id: str, hue: int, saturation: int, brightness: int) -> Dict[str, Any]:
        """Set an HSV scene on a Yeelight device."""
        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            from yeelight import SceneClass

            await loop.run_in_executor(
                None,
                lambda: bulb.set_scene(SceneClass.HSV, hue, saturation, brightness)
            )
            return {"status": "success", "action": "set_scene_hsv", "device": device_id}
        except Exception as e:
            logger.error(f"Failed to set HSV scene for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def set_scene_ct(self, device_id: str, degrees: int, brightness: int) -> Dict[str, Any]:
        """Set a color temperature scene on a Yeelight device."""
        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            from yeelight import SceneClass

            await loop.run_in_executor(
                None,
                lambda: bulb.set_scene(SceneClass.CT, degrees, brightness)
            )
            return {"status": "success", "action": "set_scene_ct", "device": device_id}
        except Exception as e:
            logger.error(f"Failed to set CT scene for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def set_scene_auto_delay_off(self, device_id: str, brightness: int, minutes: int) -> Dict[str, Any]:
        """Set an auto-delay-off scene on a Yeelight device."""
        try:
            loop = asyncio.get_running_loop()
            bulb = await self.get_bulb_connection(device_id)
            from yeelight import SceneClass

            await loop.run_in_executor(
                None,
                lambda: bulb.set_scene(SceneClass.AUTO_DELAY_OFF, brightness, minutes)
            )
            return {"status": "success", "action": "set_scene_auto_delay_off", "device": device_id}
        except Exception as e:
            logger.error(f"Failed to set auto delay off scene for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    def get_discovered_devices(self) -> List[YeelightDevice]:
        """Get list of discovered devices."""
        return list(self.discovered_devices.values())

    @staticmethod
    def _safe_int(value: Any) -> Optional[int]:
        """Safely convert value to int."""
        if value is None:
            return None
        try:
            return int(value)
        except (ValueError, TypeError):
            return None