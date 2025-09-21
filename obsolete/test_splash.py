#!/usr/bin/env python
"""Test the splash screen in an interactive terminal"""
import sys
import os

# Force TTY mode for testing
os.environ['TERM'] = 'xterm-256color'

# Add the project to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from yeelight_mcp.splash import show_splash

if __name__ == "__main__":
    # Test with no device info
    print("Testing splash screen without device info:")
    show_splash()

    print("\n" * 3)

    # Test with device info
    print("Testing splash screen with device info:")
    show_splash(ip="192.168.2.242", model="YLDP005 W3")