"""Tests for Yeelight MCP Server"""

import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from yeelight_mcp.server import YeelightMCPServer, DeviceInfo


@pytest.fixture
def server():
    """Create a YeelightMCPServer instance for testing"""
    return YeelightMCPServer()


@pytest.fixture
def mock_bulb():
    """Create a mock Yeelight bulb"""
    bulb = Mock()
    bulb.get_properties.return_value = {
        'power': 'on',
        'bright': '50',
        'rgb': '16711680',
        'ct': '3500'
    }
    return bulb


class TestYeelightMCPServer:
    """Test suite for YeelightMCPServer"""

    def test_server_initialization(self, server):
        """Test that server initializes correctly"""
        assert server.mcp is not None
        assert server.devices == {}
        assert server.bulb_connections == {}

    @patch('yeelight.discover_bulbs')
    async def test_discover_devices(self, mock_discover, server):
        """Test device discovery"""
        mock_discover.return_value = [
            {
                'ip': '192.168.1.100',
                'port': 55443,
                'capabilities': {
                    'id': 'device_1',
                    'model': 'color',
                    'name': 'Living Room'
                }
            }
        ]

        # Get the discover_devices tool
        tools = server.mcp._tools
        discover_tool = next((t for t in tools.values() if t.name == 'discover_devices'), None)
        assert discover_tool is not None

        # Call the tool
        result = await discover_tool.fn(timeout=5)

        assert result['count'] == 1
        assert len(result['devices']) == 1
        assert result['devices'][0]['id'] == 'device_1'
        assert result['devices'][0]['name'] == 'Living Room'
        assert result['devices'][0]['ip'] == '192.168.1.100'

    @patch('yeelight.Bulb')
    async def test_turn_on(self, mock_bulb_class, server):
        """Test turning on a device"""
        mock_bulb_instance = Mock()
        mock_bulb_class.return_value = mock_bulb_instance

        # Add a device to the server
        server.devices['device_1'] = DeviceInfo(
            ip='192.168.1.100',
            port=55443,
            capabilities={},
            model='color',
            id='device_1',
            name='Test Bulb'
        )

        # Get the turn_on tool
        tools = server.mcp._tools
        turn_on_tool = next((t for t in tools.values() if t.name == 'turn_on'), None)
        assert turn_on_tool is not None

        # Call the tool
        result = await turn_on_tool.fn(device_id='device_1', duration=500, effect='smooth')

        assert result['status'] == 'success'
        assert result['device_id'] == 'device_1'
        assert result['action'] == 'turned_on'
        mock_bulb_instance.turn_on.assert_called_once_with(effect='smooth', duration=500)

    @patch('yeelight.Bulb')
    async def test_set_brightness(self, mock_bulb_class, server):
        """Test setting brightness"""
        mock_bulb_instance = Mock()
        mock_bulb_class.return_value = mock_bulb_instance

        server.devices['device_1'] = DeviceInfo(
            ip='192.168.1.100',
            port=55443,
            capabilities={},
            model='color',
            id='device_1',
            name='Test Bulb'
        )

        # Get the set_brightness tool
        tools = server.mcp._tools
        brightness_tool = next((t for t in tools.values() if t.name == 'set_brightness'), None)
        assert brightness_tool is not None

        # Test valid brightness
        result = await brightness_tool.fn(device_id='device_1', brightness=75)
        assert result['status'] == 'success'
        assert result['brightness'] == 75
        mock_bulb_instance.set_brightness.assert_called_once()

        # Test invalid brightness
        result = await brightness_tool.fn(device_id='device_1', brightness=150)
        assert result['status'] == 'error'
        assert 'between 1 and 100' in result['error']

    @patch('yeelight.Bulb')
    async def test_set_rgb(self, mock_bulb_class, server):
        """Test setting RGB color"""
        mock_bulb_instance = Mock()
        mock_bulb_class.return_value = mock_bulb_instance

        server.devices['device_1'] = DeviceInfo(
            ip='192.168.1.100',
            port=55443,
            capabilities={},
            model='color',
            id='device_1',
            name='Test Bulb'
        )

        # Get the set_rgb tool
        tools = server.mcp._tools
        rgb_tool = next((t for t in tools.values() if t.name == 'set_rgb'), None)
        assert rgb_tool is not None

        # Test valid RGB
        result = await rgb_tool.fn(device_id='device_1', red=255, green=0, blue=128)
        assert result['status'] == 'success'
        assert result['color'] == {'r': 255, 'g': 0, 'b': 128}
        mock_bulb_instance.set_rgb.assert_called_once()

        # Test invalid RGB
        result = await rgb_tool.fn(device_id='device_1', red=300, green=0, blue=0)
        assert result['status'] == 'error'
        assert 'between 0 and 255' in result['error']

    def test_get_or_create_bulb_with_ip(self, server):
        """Test getting bulb by IP address"""
        with patch('yeelight.Bulb') as mock_bulb_class:
            mock_bulb_instance = Mock()
            mock_bulb_class.return_value = mock_bulb_instance

            bulb = server._get_or_create_bulb('192.168.1.100')

            assert bulb == mock_bulb_instance
            mock_bulb_class.assert_called_once_with('192.168.1.100')
            assert '192.168.1.100' in server.bulb_connections

    def test_get_or_create_bulb_with_id(self, server):
        """Test getting bulb by device ID"""
        server.devices['device_1'] = DeviceInfo(
            ip='192.168.1.100',
            port=55443,
            capabilities={},
            model='color',
            id='device_1',
            name='Test Bulb'
        )

        with patch('yeelight.Bulb') as mock_bulb_class:
            mock_bulb_instance = Mock()
            mock_bulb_class.return_value = mock_bulb_instance

            bulb = server._get_or_create_bulb('device_1')

            assert bulb == mock_bulb_instance
            mock_bulb_class.assert_called_once_with('192.168.1.100')
            assert 'device_1' in server.bulb_connections

    def test_get_or_create_bulb_not_found(self, server):
        """Test error when device not found"""
        with pytest.raises(ValueError) as exc_info:
            server._get_or_create_bulb('unknown_device')

        assert 'not found' in str(exc_info.value)

    async def test_list_devices_resource(self, server):
        """Test the devices list resource"""
        # Add some devices
        server.devices = {
            'device_1': DeviceInfo(
                ip='192.168.1.100',
                port=55443,
                capabilities={},
                model='color',
                id='device_1',
                name='Living Room'
            ),
            'device_2': DeviceInfo(
                ip='192.168.1.101',
                port=55443,
                capabilities={},
                model='mono',
                id='device_2',
                name='Bedroom'
            )
        }

        # Get the resource
        resources = server.mcp._resources
        list_resource = next((r for r in resources.values() if r.uri == 'devices://list'), None)
        assert list_resource is not None

        # Call the resource
        result = await list_resource.fn()
        data = json.loads(result)

        assert data['count'] == 2
        assert len(data['devices']) == 2
        assert any(d['name'] == 'Living Room' for d in data['devices'])
        assert any(d['name'] == 'Bedroom' for d in data['devices'])