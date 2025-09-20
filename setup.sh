#!/bin/bash

# Yeelight MCP Server Setup Script

echo "======================================"
echo "Yeelight MCP Server Setup"
echo "======================================"
echo ""

# Check Python version
python_version=$(python3 --version 2>&1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
required_version="3.10"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "❌ Error: Python 3.10 or higher is required (found $python_version)"
    exit 1
fi

echo "✅ Python version check passed ($python_version)"

# Check if uv is installed
if command -v uv &> /dev/null; then
    echo "✅ uv is installed"
    echo ""
    echo "Installing dependencies with uv..."
    uv pip install -e .
else
    echo "⚠️  uv not found, using pip instead"
    echo ""

    # Create virtual environment if it doesn't exist
    if [ ! -d ".venv" ]; then
        echo "Creating virtual environment..."
        python3 -m venv .venv
    fi

    # Activate virtual environment
    echo "Activating virtual environment..."
    source .venv/bin/activate

    # Install dependencies
    echo "Installing dependencies..."
    pip install -e .
fi

echo ""
echo "======================================"
echo "Installation Complete!"
echo "======================================"
echo ""
echo "Next steps:"
echo ""
echo "1. Test your Yeelight connection:"
echo "   python example_usage.py"
echo ""
echo "2. Add to Claude Desktop config:"
echo "   See README.md for configuration details"
echo ""
echo "3. Make sure LAN Control is enabled in your Yeelight app!"
echo ""
echo "======================================"