#!/usr/bin/env python
"""
Example usage script for testing Yeelight MCP Server functionality

This script demonstrates how to use the Yeelight library directly
to test if your bulbs are accessible before using the MCP server.
"""

import yeelight
import time
import sys


def test_discovery():
    """Test device discovery"""
    print("Discovering Yeelight devices on the network...")
    print("Make sure LAN Control is enabled in the Yeelight app!")
    print("-" * 50)

    bulbs = yeelight.discover_bulbs(timeout=10)

    if not bulbs:
        print("No devices found!")
        print("\nTroubleshooting tips:")
        print("1. Ensure your Yeelight device is powered on")
        print("2. Check that LAN Control is enabled in the Yeelight app")
        print("3. Verify your computer is on the same network as the bulb")
        print("4. Try disabling firewall temporarily")
        return None

    print(f"Found {len(bulbs)} device(s):\n")
    for i, bulb in enumerate(bulbs, 1):
        print(f"Device {i}:")
        print(f"  IP: {bulb['ip']}")
        print(f"  Port: {bulb['port']}")
        caps = bulb.get('capabilities', {})
        print(f"  ID: {caps.get('id', 'N/A')}")
        print(f"  Model: {caps.get('model', 'N/A')}")
        print(f"  Name: {caps.get('name', 'N/A')}")
        print(f"  Power: {caps.get('power', 'N/A')}")
        print(f"  Brightness: {caps.get('bright', 'N/A')}")
        print()

    return bulbs[0]['ip'] if bulbs else None


def test_control(ip_address):
    """Test basic bulb control"""
    print(f"\nTesting control of bulb at {ip_address}")
    print("-" * 50)

    try:
        bulb = yeelight.Bulb(ip_address)

        # Get current properties
        print("Getting current properties...")
        props = bulb.get_properties()
        print(f"Current state: {props}\n")

        # Test power
        print("Testing power control...")
        print("  Turning on...")
        bulb.turn_on()
        time.sleep(1)

        print("  Setting brightness to 50%...")
        bulb.set_brightness(50)
        time.sleep(1)

        # Test colors (if supported)
        if props.get('rgb') is not None:
            print("\nTesting color control...")
            colors = [
                ("Red", 255, 0, 0),
                ("Green", 0, 255, 0),
                ("Blue", 0, 0, 255),
                ("White", 255, 255, 255)
            ]

            for name, r, g, b in colors:
                print(f"  Setting color to {name}...")
                bulb.set_rgb(r, g, b)
                time.sleep(1)

        # Test color temperature
        if props.get('ct') is not None:
            print("\nTesting color temperature...")
            temps = [
                ("Warm", 2700),
                ("Neutral", 4000),
                ("Cool", 6500)
            ]

            for name, temp in temps:
                print(f"  Setting to {name} ({temp}K)...")
                bulb.set_color_temp(temp)
                time.sleep(1)

        print("\nAll tests completed successfully!")
        return True

    except Exception as e:
        print(f"Error during control test: {e}")
        return False


def test_color_flow(ip_address):
    """Test color flow animation"""
    print(f"\nTesting color flow on bulb at {ip_address}")
    print("-" * 50)

    try:
        bulb = yeelight.Bulb(ip_address)

        # Create a rainbow flow
        flow = yeelight.Flow(
            count=2,  # Repeat twice
            transitions=[
                yeelight.RGBTransition(255, 0, 0, 1000, 100),    # Red
                yeelight.RGBTransition(255, 165, 0, 1000, 100),  # Orange
                yeelight.RGBTransition(255, 255, 0, 1000, 100),  # Yellow
                yeelight.RGBTransition(0, 255, 0, 1000, 100),    # Green
                yeelight.RGBTransition(0, 0, 255, 1000, 100),    # Blue
                yeelight.RGBTransition(128, 0, 128, 1000, 100),  # Purple
            ]
        )

        print("Starting rainbow color flow (will run for ~12 seconds)...")
        bulb.start_flow(flow)
        time.sleep(13)

        print("Stopping color flow...")
        bulb.stop_flow()

        print("Color flow test completed!")
        return True

    except Exception as e:
        print(f"Error during color flow test: {e}")
        return False


def main():
    """Main test function"""
    print("=" * 50)
    print("Yeelight MCP Server - Connection Test")
    print("=" * 50)
    print()

    # Test discovery
    ip = test_discovery()

    if not ip:
        print("\nNo devices found to test. Exiting.")
        sys.exit(1)

    # Ask user if they want to test control
    print("\n" + "=" * 50)
    response = input("Do you want to test bulb control? (y/n): ")

    if response.lower() == 'y':
        success = test_control(ip)

        if success:
            print("\n" + "=" * 50)
            response = input("Do you want to test color flow animation? (y/n): ")

            if response.lower() == 'y':
                test_color_flow(ip)

    print("\n" + "=" * 50)
    print("Testing complete!")
    print("\nYour Yeelight device is accessible and ready for MCP control.")
    print("You can now use the MCP server with Claude Desktop or other MCP clients.")


if __name__ == "__main__":
    main()