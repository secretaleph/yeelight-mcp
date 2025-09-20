# Yeelight MCP Server

An MCP (Model Context Protocol) server for controlling Yeelight smart lamps. This server allows AI assistants like Claude to discover and control Yeelight devices on your local network.

## Features

- Device discovery on local network
- Power control (on/off/toggle)
- Brightness adjustment
- Color control (RGB, HSV, Color Temperature)
- Color flow animations
- Scene presets
- Real-time device status

## Prerequisites

- Python 3.10 or higher
- Yeelight smart lamp(s) on your local network
- LAN Control enabled on your Yeelight devices

## Enabling LAN Control

Before using this server, you must enable LAN Control on your Yeelight devices:

1. Open the Yeelight app on your phone
2. Select your device
3. Go to device settings
4. Enable "LAN Control" (may be called "Developer Mode" on older versions)
5. Note your device's IP address if needed

## Installation

### Using uv (Recommended)

```bash
# Clone the repository
git clone https://github.com/yourusername/yeelight-mcp.git
cd yeelight-mcp

# Install with uv
uv pip install -e .
```

### Using pip

```bash
# Clone the repository
git clone https://github.com/yourusername/yeelight-mcp.git
cd yeelight-mcp

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install
pip install -e .
```

## Configuration

### For Claude Desktop

Add to your Claude Desktop configuration file:

**macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
**Windows:** `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "yeelight": {
      "command": "uv",
      "args": ["run", "yeelight-mcp"],
      "env": {}
    }
  }
}
```

Or if using Python directly:

```json
{
  "mcpServers": {
    "yeelight": {
      "command": "python",
      "args": ["-m", "yeelight_mcp.server"],
      "env": {}
    }
  }
}
```

## Available Tools

### Device Discovery

- `discover_devices` - Scan network for Yeelight devices

### Power Control

- `turn_on` - Turn on a device
- `turn_off` - Turn off a device
- `toggle` - Toggle device power state

### Brightness & Color

- `set_brightness` - Adjust brightness (1-100)
- `set_rgb` - Set RGB color
- `set_hsv` - Set HSV color
- `set_color_temp` - Set color temperature (1700-6500K)

### Advanced Features

- `start_color_flow` - Start color animation sequence
- `stop_color_flow` - Stop current animation
- `set_scene` - Apply predefined scenes
- `get_properties` - Get device status and properties

## Usage Examples

After configuring the server in Claude Desktop, you can use natural language commands:

- "Discover all Yeelight devices on my network"
- "Turn on the living room light"
- "Set the bedroom lamp to 50% brightness"
- "Change the desk light to warm white (3000K)"
- "Make the lamp red"
- "Start a rainbow color flow on my lamp"
- "What's the current status of my lights?"

## Resources

The server also provides MCP resources for querying device information:

- `devices://list` - List all discovered devices
- `device://[device_id]/status` - Get specific device status

## Troubleshooting

### Devices Not Found

1. Ensure devices are on the same network as your computer
2. Check that LAN Control is enabled in the Yeelight app
3. Try increasing the discovery timeout
4. Check firewall settings (UDP port for discovery, TCP port 55443 for control)

### Connection Issues

1. Verify the device IP address
2. Ensure no firewall is blocking port 55443
3. Check that the device firmware is up to date
4. Try power cycling the device

### Rate Limiting

Yeelight devices have a rate limit of 60 commands per minute. If you encounter rate limiting:
- Reduce command frequency
- Use longer transition durations
- Consider implementing command batching

## Development

### Running Tests

```bash
# Run tests
python -m pytest tests/

# Run with coverage
python -m pytest tests/ --cov=yeelight_mcp
```

### Project Structure

```
yeelight-mcp/
├── yeelight_mcp/
│   ├── __init__.py
│   └── server.py       # Main MCP server implementation
├── tests/
│   └── test_server.py  # Server tests
├── pyproject.toml      # Project configuration
└── README.md           # This file
```

## Security Notes

- This server operates on your local network only
- Commands are not encrypted (Yeelight protocol limitation)
- Only devices with LAN Control enabled are accessible
- No cloud connectivity required

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

MIT

## Acknowledgments

- Built with [python-yeelight](https://github.com/skorokithakis/python-yeelight) library
- Uses the [Model Context Protocol](https://github.com/modelcontextprotocol) SDK
- Compatible with [Claude Desktop](https://claude.ai) and other MCP clients