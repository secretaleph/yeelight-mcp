#!/usr/bin/env python
"""
Simple splash screen for Yeelight MCP Server that works everywhere
"""

def show_splash():
    """Display a cool splash screen"""

    splash = """
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║                    💡 YEELIGHT MCP SERVER 💡                ║
║                                                              ║
║            ╭─────────────────────────────────╮              ║
║            │         ╭─────╮                 │              ║
║            │        ╱  ◉ ◉  ╲                │              ║
║            │       │    ▽    │               │              ║
║            │        ╲  ___  ╱                │              ║
║            │         ╰─┬─┬─╯                 │              ║
║            │         ══╧═╧══                 │              ║
║            ╰─────────────────────────────────╯              ║
║                                                              ║
║           Model Context Protocol for Smart Lighting          ║
║                                                              ║
║  ▸ Quantum photon matrix initialized         ✓              ║
║  ▸ RGB spectrum analyzer calibrated          ✓              ║
║  ▸ Bulb telepathy link established           ✓              ║
║  ▸ Tungsten filaments warmed up              ✓              ║
║  ▸ Synchronized with speed of light          ✓              ║
║                                                              ║
║           ✨ READY TO ILLUMINATE YOUR WORLD ✨              ║
║                                                              ║
║  Status: MCP Server Active                                  ║
║  Network: Scanning for bulbs...                             ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
"""

    print(splash)

if __name__ == "__main__":
    show_splash()