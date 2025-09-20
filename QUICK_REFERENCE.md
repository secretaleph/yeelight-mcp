# Yeelight MCP Server - Quick Reference

## Setup Checklist

- [ ] Enable "LAN Control" in Yeelight app
- [ ] Note device IP address (optional)
- [ ] Install Python 3.10+
- [ ] Run `./setup.sh` or `pip install -e .`
- [ ] Test with `python example_usage.py`
- [ ] Configure Claude Desktop (see below)

## Claude Desktop Configuration

Add to config file:
- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "yeelight": {
      "command": "uv",
      "args": ["run", "yeelight-mcp"]
    }
  }
}
```

## Available Commands

### Discovery
| Command | Description | Example |
|---------|-------------|---------|
| `discover_devices` | Find all Yeelight devices | "Discover my lights" |

### Power Control
| Command | Description | Example |
|---------|-------------|---------|
| `turn_on` | Turn on light | "Turn on the living room light" |
| `turn_off` | Turn off light | "Turn off all lights" |
| `toggle` | Toggle light state | "Toggle the bedroom lamp" |

### Brightness & Color
| Command | Description | Example |
|---------|-------------|---------|
| `set_brightness` | Set brightness (1-100) | "Set brightness to 50%" |
| `set_rgb` | Set RGB color | "Make it red" / "Set color to RGB(255,0,128)" |
| `set_hsv` | Set HSV color | "Set hue to 180 and saturation to 100" |
| `set_color_temp` | Set temperature (1700-6500K) | "Set to warm white" / "Set to 3000K" |

### Advanced Features
| Command | Description | Example |
|---------|-------------|---------|
| `start_color_flow` | Start animation | "Start a rainbow effect" |
| `stop_color_flow` | Stop animation | "Stop the color animation" |
| `get_properties` | Get device status | "What's the status of my lamp?" |
| `set_scene` | Apply preset scene | "Apply reading scene" |

## Common Use Cases

### Morning Routine
```
"Turn on bedroom light and set to warm white at 30% brightness"
```

### Movie Mode
```
"Dim living room lights to 10% and set color to deep blue"
```

### Reading Mode
```
"Set desk lamp to neutral white (4000K) at 80% brightness"
```

### Party Mode
```
"Start a color flow with rainbow colors on all lights"
```

### Bedtime
```
"Turn off all lights"
```

## Color Temperature Guide

| Temperature | Description | Best For |
|-------------|-------------|----------|
| 1700-2400K | Very Warm (Candlelight) | Relaxing, bedtime |
| 2700-3000K | Warm White | Living spaces, dining |
| 3500-4100K | Neutral White | Kitchen, bathroom |
| 5000-5500K | Cool White | Office, reading |
| 6000-6500K | Daylight | Task lighting, art |

## Troubleshooting

### Device Not Found
1. Check LAN Control is enabled
2. Verify same network
3. Try IP address directly: `"Turn on 192.168.1.100"`

### Commands Not Working
1. Check rate limit (60/min)
2. Verify device power
3. Update device firmware

### Connection Issues
1. Check firewall (port 55443)
2. Restart device
3. Re-enable LAN Control

## Resources

- **List devices**: `devices://list`
- **Device status**: `device://[device_id]/status`

## Tips

1. Use device names from Yeelight app for easier control
2. Smooth transitions look better than sudden changes
3. Group commands together for scenes
4. Save favorite colors as scenes in Yeelight app
5. Use discovery first to see all available devices