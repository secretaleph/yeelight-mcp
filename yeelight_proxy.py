#!/usr/bin/env python
"""
HTTP Proxy for Yeelight control
Runs on localhost to bridge between sandboxed MCP and local network
"""

import json
import yeelight
from flask import Flask, request, jsonify
import logging

app = Flask(__name__)
logging.basicConfig(level=logging.DEBUG)

# Cache bulb connections
bulbs = {}

def get_bulb(ip):
    """Get or create bulb connection"""
    if ip not in bulbs:
        bulbs[ip] = yeelight.Bulb(ip)
    return bulbs[ip]

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"})

@app.route('/discover', methods=['GET'])
def discover():
    """Discover bulbs on network"""
    try:
        timeout = request.args.get('timeout', 5, type=int)
        found = yeelight.discover_bulbs(timeout=timeout)
        return jsonify({"status": "success", "bulbs": found})
    except Exception as e:
        return jsonify({"status": "error", "error": str(e)}), 500

@app.route('/control/<ip>', methods=['POST'])
def control(ip):
    """Control a bulb"""
    try:
        data = request.json
        method = data.get('method')
        params = data.get('params', {})

        bulb = get_bulb(ip)

        # Map methods to bulb functions
        if method == 'turn_on':
            bulb.turn_on(**params)
        elif method == 'turn_off':
            bulb.turn_off(**params)
        elif method == 'toggle':
            bulb.toggle()
        elif method == 'set_brightness':
            bulb.set_brightness(params['brightness'], **{k: v for k, v in params.items() if k != 'brightness'})
        elif method == 'set_rgb':
            bulb.set_rgb(params['red'], params['green'], params['blue'],
                        **{k: v for k, v in params.items() if k not in ['red', 'green', 'blue']})
        elif method == 'set_color_temp':
            bulb.set_color_temp(params['temperature'], **{k: v for k, v in params.items() if k != 'temperature'})
        elif method == 'get_properties':
            props = bulb.get_properties()
            return jsonify({"status": "success", "properties": props})
        else:
            return jsonify({"status": "error", "error": f"Unknown method: {method}"}), 400

        return jsonify({"status": "success", "method": method})

    except Exception as e:
        logging.error(f"Error controlling {ip}: {e}")
        return jsonify({"status": "error", "error": str(e)}), 500

if __name__ == '__main__':
    import sys
    import os

    # Suppress Flask development server warning in production
    os.environ['WERKZEUG_RUN_MAIN'] = 'true'

    # Only print startup message if not started by MCP
    if '--quiet' not in sys.argv:
        print("Starting Yeelight HTTP Proxy on http://localhost:8765")
        print("This proxy bridges between sandboxed MCP and local network")

    # Disable debug in production
    debug_mode = '--debug' in sys.argv
    app.run(host='127.0.0.1', port=8765, debug=debug_mode)