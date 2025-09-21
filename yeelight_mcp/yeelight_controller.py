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

logger = logging.getLogger(__name__)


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
        self._discovery_lock = asyncio.Lock()

    async def discover_devices(self, timeout: int = 5) -> List[YeelightDevice]:
        """Discover Yeelight devices on the network."""
        async with self._discovery_lock:
            try:
                # Run synchronous discovery in executor
                loop = asyncio.get_event_loop()
                bulbs = await loop.run_in_executor(
                    None, yeelight.discover_bulbs, timeout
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
            loop = asyncio.get_event_loop()
            bulb = await self.get_bulb_connection(device_id)
            await loop.run_in_executor(
                None, bulb.turn_on, effect, duration
            )
            return {"status": "success", "action": "turn_on", "device": device_id}
        except Exception as e:
            logger.error(f"Failed to turn on {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def turn_off(self, device_id: str, duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
        """Turn off a Yeelight device."""
        try:
            loop = asyncio.get_event_loop()
            bulb = await self.get_bulb_connection(device_id)
            await loop.run_in_executor(
                None, bulb.turn_off, effect, duration
            )
            return {"status": "success", "action": "turn_off", "device": device_id}
        except Exception as e:
            logger.error(f"Failed to turn off {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def toggle(self, device_id: str) -> Dict[str, Any]:
        """Toggle a Yeelight device on/off."""
        try:
            loop = asyncio.get_event_loop()
            bulb = await self.get_bulb_connection(device_id)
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
            loop = asyncio.get_event_loop()
            bulb = await self.get_bulb_connection(device_id)
            await loop.run_in_executor(
                None, bulb.set_brightness, brightness, effect, duration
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
            loop = asyncio.get_event_loop()
            bulb = await self.get_bulb_connection(device_id)
            await loop.run_in_executor(
                None, bulb.set_rgb, red, green, blue, effect, duration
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
            loop = asyncio.get_event_loop()
            bulb = await self.get_bulb_connection(device_id)
            await loop.run_in_executor(
                None, bulb.set_color_temp, temperature, effect, duration
            )
            return {"status": "success", "action": "set_color_temp",
                   "temperature": temperature, "device": device_id}
        except Exception as e:
            logger.error(f"Failed to set color temp for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def get_properties(self, device_id: str) -> Dict[str, Any]:
        """Get current properties of a Yeelight device."""
        try:
            loop = asyncio.get_event_loop()
            bulb = await self.get_bulb_connection(device_id)
            props = await loop.run_in_executor(None, bulb.get_properties)
            return {"status": "success", "properties": props, "device": device_id}
        except Exception as e:
            logger.error(f"Failed to get properties for {device_id}: {e}")
            return {"status": "error", "error": str(e), "device": device_id}

    async def set_hsv(self, device_id: str, hue: int, saturation: int,
                     duration: int = 500, effect: str = "smooth") -> Dict[str, Any]:
        """Set HSV color of a Yeelight device."""
        if not (0 <= hue <= 360 and 0 <= saturation <= 100):
            return {"status": "error", "error": "Hue must be 0-360, saturation 0-100"}

        try:
            loop = asyncio.get_event_loop()
            bulb = await self.get_bulb_connection(device_id)
            await loop.run_in_executor(
                None, bulb.set_hsv, hue, saturation, effect, duration
            )
            return {"status": "success", "action": "set_hsv",
                   "hsv": [hue, saturation], "device": device_id}
        except Exception as e:
            logger.error(f"Failed to set HSV for {device_id}: {e}")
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