#!/usr/bin/env python
"""
Splash screen for Yeelight MCP Server
"""

import sys
import time
import random
from typing import Optional
import shutil

class Colors:
    """ANSI color codes for terminal output"""
    YELLOW = '\033[93m'
    GOLD = '\033[33m'
    ORANGE = '\033[38;5;208m'
    WHITE = '\033[97m'
    CYAN = '\033[96m'
    BLUE = '\033[94m'
    PURPLE = '\033[95m'
    GREEN = '\033[92m'
    RED = '\033[91m'
    GRAY = '\033[90m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    ITALIC = '\033[3m'
    UNDERLINE = '\033[4m'
    BLINK = '\033[5m'
    RESET = '\033[0m'
    CLEAR_LINE = '\033[2K'
    CURSOR_UP = '\033[A'

    # Gradient from dark to bright yellow (bulb effect)
    GRADIENT = [
        '\033[38;5;236m',  # Very dark
        '\033[38;5;238m',  # Dark gray
        '\033[38;5;240m',  # Gray
        '\033[38;5;242m',  # Light gray
        '\033[38;5;94m',   # Brown
        '\033[38;5;136m',  # Dark yellow
        '\033[38;5;178m',  # Yellow
        '\033[38;5;220m',  # Bright yellow
        '\033[38;5;226m',  # Very bright yellow
        '\033[38;5;227m',  # Almost white
    ]

def get_terminal_width() -> int:
    """Get terminal width, default to 80 if not available"""
    return shutil.get_terminal_size((80, 20)).columns

def center_text(text: str, width: Optional[int] = None) -> str:
    """Center text based on terminal width"""
    if width is None:
        width = get_terminal_width()
    padding = (width - len(text)) // 2
    return " " * padding + text

def print_centered(text: str, color: str = "", end: str = "\n"):
    """Print centered colored text"""
    width = get_terminal_width()
    lines = text.split('\n')
    for line in lines:
        # Strip ANSI codes for proper centering
        clean_line = line
        for code in [Colors.YELLOW, Colors.GOLD, Colors.WHITE, Colors.CYAN,
                     Colors.BLUE, Colors.PURPLE, Colors.GREEN, Colors.RESET,
                     Colors.BOLD, Colors.DIM, Colors.ITALIC]:
            clean_line = clean_line.replace(code, '')

        padding = (width - len(clean_line)) // 2
        print(" " * padding + color + line + Colors.RESET, end=end)
        if end != "\n" and lines.index(line) < len(lines) - 1:
            print()  # New line for multi-line text

def animate_bulb_glow():
    """Animate a glowing bulb effect"""
    bulb_frames = [
        """
           💡
        """,
        """
          ✨💡✨
        """,
        """
         ✨ 💡 ✨
        """,
        """
        ✨  💡  ✨
        """,
    ]

    for _ in range(2):
        for frame in bulb_frames:
            print(Colors.CLEAR_LINE + "\r", end="")
            print_centered(frame, Colors.YELLOW, end="")
            time.sleep(0.15)
            print(Colors.CURSOR_UP, end="")

    print(Colors.CLEAR_LINE + "\r", end="")
    print_centered("✨  💡  ✨", Colors.YELLOW)

def print_splash(animated: bool = False):
    """Print the main splash screen with optional animations"""
    width = get_terminal_width()

    # Clear screen
    print("\033[2J\033[H", end="")

    # ASCII Art Logo - Stylized Yeelight bulb
    logo = r"""
    ╭─────────────────────────────────╮
    │                                 │
    │           ╭─────╮               │
    │          ╱       ╲              │
    │         │  ◉   ◉ │             │
    │         │    ▽    │             │
    │          ╲  ___  ╱              │
    │           ╰─┬─┬─╯               │
    │             │ │                 │
    │           ══╧═╧══               │
    │                                 │
    ╰─────────────────────────────────╯
    """

    # Animated gradient logo reveal
    logo_lines = logo.strip().split('\n')
    for i, line in enumerate(logo_lines):
        color = Colors.GRADIENT[min(i, len(Colors.GRADIENT)-1)]
        print_centered(line, color)
        time.sleep(0.05)

    time.sleep(0.3)

    # Title with typewriter effect
    title = "YEELIGHT MCP SERVER"
    subtitle = "Model Context Protocol for Smart Lighting"

    print()
    # Typewriter effect for title
    title_line = ""
    for char in title:
        title_line += char
        print(Colors.CLEAR_LINE + "\r", end="")
        print_centered(f"{Colors.BOLD}{Colors.YELLOW}{title_line}{Colors.RESET}", end="")
        time.sleep(0.05)
    print()

    # Fade in subtitle
    for i in range(len(Colors.GRADIENT)):
        print(Colors.CLEAR_LINE + "\r", end="")
        print_centered(subtitle, Colors.GRADIENT[i], end="")
        time.sleep(0.05)
    print()

    print()

    # Animated loading sequence
    loading_messages = [
        ("Initializing quantum photon matrix", Colors.CYAN),
        ("Calibrating RGB spectrum analyzer", Colors.PURPLE),
        ("Establishing bulb telepathy link", Colors.BLUE),
        ("Warming up the tungsten filaments", Colors.ORANGE),
        ("Synchronizing with the speed of light", Colors.YELLOW),
    ]

    for message, color in loading_messages:
        # Progress bar animation
        print_centered(f"{color}▸ {message}...{Colors.RESET}")

        # Animated progress bar
        bar_width = min(40, width - 20)
        for i in range(bar_width + 1):
            progress = "█" * i + "░" * (bar_width - i)
            percentage = int((i / bar_width) * 100)
            bar_text = f"  [{progress}] {percentage}%  "
            print(Colors.CLEAR_LINE + "\r", end="")
            print_centered(bar_text, Colors.GRAY, end="")
            time.sleep(random.uniform(0.01, 0.03))
        print()
        time.sleep(0.2)

    print()

    # Final message with pulsing effect
    ready_msg = "✨ READY TO ILLUMINATE YOUR WORLD ✨"
    for _ in range(3):
        for color in [Colors.DIM, Colors.YELLOW, Colors.BOLD + Colors.YELLOW, Colors.YELLOW, Colors.DIM]:
            print(Colors.CLEAR_LINE + "\r", end="")
            print_centered(ready_msg, color, end="")
            time.sleep(0.15)
    print()

    print()
    print_centered("─" * 40, Colors.GRAY)
    print()

def print_status(ip: Optional[str] = None, model: Optional[str] = None):
    """Print server status information"""
    status_lines = []

    if ip:
        status_lines.append(f"{Colors.GREEN}●{Colors.RESET} Bulb Connected: {Colors.CYAN}{ip}{Colors.RESET}")
    else:
        status_lines.append(f"{Colors.YELLOW}●{Colors.RESET} Scanning for bulbs...")

    if model:
        status_lines.append(f"{Colors.BLUE}📱{Colors.RESET} Model: {Colors.PURPLE}{model}{Colors.RESET}")

    status_lines.append(f"{Colors.GRAY}🔌 MCP Server Active{Colors.RESET}")

    for line in status_lines:
        print_centered(line)

    print()
    print_centered("─" * 40, Colors.GRAY)

def show_splash(ip: Optional[str] = None, model: Optional[str] = None):
    """Main entry point to show the splash screen"""
    try:
        # Always show the splash, even in non-TTY
        print_splash()
        print_status(ip, model)

    except Exception as e:
        # Fallback for any display issues
        print("Yeelight MCP Server")
        print("Starting...")
        print(f"(Splash screen error: {e})")

if __name__ == "__main__":
    # Test the splash screen
    show_splash("192.168.1.100", "YLDP005 W3")