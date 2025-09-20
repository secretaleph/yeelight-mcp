# Yeelight MCP Server - Project Context

## Project Overview
MCP (Model Context Protocol) server for controlling Yeelight smart lamps, specifically designed to work with the problematic W3 (YLDP005) model.

## Current Setup
- **Office Floor Lamp**: Yeelight W3 E27 (YLDP005) - ambient lighting for late work
- **Network**: Arch laptop hotspot (stationary in office, bypasses eduroam WPA2 Enterprise)
- **Machines**: Mac, Arch laptop (hosting hotspot), all on Tailscale
- **Bulb IP**: 192.168.2.242 (on Arch hotspot network)

## Known Issues & Workarounds

### W3 Connection Issues
1. **Setup Requirements**:
   - Disable 4G/mobile data on phone
   - Connect to bulb WiFi multiple times during setup
   - Use 2.4 GHz network only (no 5 GHz support)
   - Simple passwords (no special characters)
   - Stay within 3 feet during pairing

2. **Network Limitations**:
   - Single network memory (one WiFi at a time)
   - No WPA2 Enterprise support (can't use eduroam)
   - Requires active WiFi 24/7 (no offline mode)
   - Rate limited to 60 commands/minute

3. **Current Workaround**:
   - Mac creates hotspot for W3
   - Hotspot must run whenever bulb needs to work
   - Physical switch fallback when network unavailable

## File Structure
```
yeelight-mcp/
├── yeelight_mcp/
│   └── server.py          # Main MCP server (FastMCP implementation)
├── tests/
│   └── test_server.py     # Unit tests
├── example_usage.py       # Test script for bulb connection
├── setup.sh              # Installation script
└── pyproject.toml        # Project configuration
```

## Key Components

### MCP Tools Available
- `discover_devices` - Network discovery
- `turn_on/off/toggle` - Power control
- `set_brightness` - Dimming (1-100%)
- `set_rgb/hsv` - Color control
- `set_color_temp` - White temperature (1700-6500K)
- `start/stop_color_flow` - Animations
- `get_properties` - Device status
- `set_scene` - Preset scenes

### Resources
- `devices://list` - List discovered devices
- `device://[device_id]/status` - Individual device status

## Installation

```bash
# Create virtual environment and install
uv venv
source .venv/bin/activate
uv pip install -e .

# Or use setup script
./setup.sh
```

## Testing

```bash
# Test discovery and control
python example_usage.py

# Run test suite
python -m pytest tests/
```

## Direct Control (Skip Discovery)

When discovery fails or on Mac's own hotspot:
```python
import yeelight
bulb = yeelight.Bulb("192.168.2.2")  # Use known IP directly
bulb.turn_on()
```

## Command Line Testing

```bash
# Test if bulb responds (replace with actual IP)
echo '{"id":1,"method":"get_prop","params":["power"]}\r\n' | nc 192.168.1.100 55443

# Toggle bulb
echo '{"id":1,"method":"toggle","params":[]}\r\n' | nc 192.168.1.100 55443
```

## Remote Access via Tailscale

To control from anywhere:
1. Run MCP server on Tailscale-enabled machine
2. Server accesses bulb on local network
3. Access server remotely via Tailscale

```bash
# Advertise local subnet through Tailscale
tailscale up --advertise-routes=192.168.1.0/24
```

## Future Improvements

- [ ] Auto-start hotspot when arriving at office
- [ ] Fallback to hardcoded IPs when discovery fails
- [ ] Music mode for unlimited commands
- [ ] Integration with office presence detection
- [ ] Replace W3 with WiZ bulbs (on order)

## Notes

- W3 is the worst Yeelight model - connection issues are not your fault
- WiZ bulbs ordered as replacement for reliable operation
- LAN Control must be enabled in Yeelight app
- Bulb forgets settings if WiFi network changes