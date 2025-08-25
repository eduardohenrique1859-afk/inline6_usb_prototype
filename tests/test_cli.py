"""Testes rigorosos para módulo cli.py"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from io import StringIO
import sys
import binascii
from src.cli import (
    _hex_to_bytes, cmd_list, cmd_info, cmd_read, 
    cmd_loop_read, cmd_write, main
)
from src.inline6_usb import USBOpenError, USBTransferError


class TestHexToBytes:
    """Testes para função _hex_to_bytes"""
    
    def test_simple_hex(self):
        """Teste com hex simples"""
        result = _hex_to_bytes("01 02 03 04")
        assert result == b'\x01\x02\x03\x04'
    
    def test_hex_no_spaces(self):
        """Teste com hex sem espaços"""
        result = _hex_to_bytes("01020304")
        assert result == b'\x01\x02\x03\x04'
    
    def test_hex_with_tabs_newlines(self):
        """Teste com tabs e newlines"""
        result = _hex_to_bytes("01\t02\n03 04")
        assert result == b'\x01\x02\x03\x04'
    
    def test_invalid_hex(self):
        """Teste com hex inválido"""
        with pytest.raises(binascii.Error):
            _hex_to_bytes("XYZ")
    
    def test_odd_length_hex(self):
        """Teste com comprimento ímpar"""
        with pytest.raises(binascii.Error):
            _hex_to_bytes("123")
    
    def test_empty_hex(self):
        """Teste com string vazia"""
        result = _hex_to_bytes("")
        assert result == b''


class TestCmdList:
    """Testes para comando list"""
    
    @patch('src.cli.Inline6USB.discover')
    @patch('builtins.print')
    def test_list_no_devices(self, mock_print, mock_discover):
        """Teste com nenhum dispositivo"""
        mock_discover.return_value = []
        args = Mock()
        
        result = cmd_list(args)
        assert result == 1
        mock_print.assert_called_with("Nenhum INLINE6 encontrado.")
    
    @patch('src.cli.Inline6USB.discover')
    @patch('builtins.print')
    def test_list_with_devices(self, mock_print, mock_discover):
        """Teste com dispositivos"""
        mock_discover.return_value = [
            {
                'bus': 1, 'address': 5,
                'idVendor': 0x0AFE, 'idProduct': 0x0004,
                'manufacturer': 'Cummins', 'product': 'INLINE6', 'serial': '123456'
            },
            {
                'bus': 2, 'address': 3,
                'idVendor': 0x0AFE, 'idProduct': 0x0004,
                'manufacturer': None, 'product': None, 'serial': None
            }
        ]
        args = Mock()
        
        result = cmd_list(args)
        assert result == 0
        assert mock_print.call_count == 2
    
    @patch('src.cli.Inline6USB.discover')
    @patch('builtins.print')
    def test_list_with_partial_info(self, mock_print, mock_discover):
        """Teste com informações parciais"""
        mock_discover.return_value = [
            {
                'bus': None, 'address': None,
                'idVendor': 0x0AFE, 'idProduct': 0x0004,
                'manufacturer': 'Cummins', 'product': None, 'serial': '123456'
            }
        ]
        args = Mock()
        
        result = cmd_list(args)
        assert result == 0
        mock_print.assert_called()


class TestCmdInfo:
    """Testes para comando info"""
    
    @patch('src.cli.Inline6USB')
    @patch('builtins.print')
    def test_info_success(self, mock_print, mock_usb_class):
        """Teste de info bem-sucedido"""
        mock_device = Mock()
        mock_device.get_info.return_value = {
            'vendor_id': 0x0AFE,
            'product_id': 0x0004,
            'manufacturer': 'Cummins',
            'product': 'INLINE6',
            'serial': '123456',
            'endpoints': 'EndpointPair(...)'
        }
        mock_usb_class.return_value = mock_device
        
        args = Mock()
        args.index = 0
        
        result = cmd_info(args)
        assert result == 0
        mock_device.open.assert_called_once_with(index=0)
        mock_device.close.assert_called_once()
        mock_print.assert_called()
    
    @patch('src.cli.Inline6USB')
    @patch('builtins.print')
    def test_info_usb_open_error(self, mock_print, mock_usb_class):
        """Teste de info com erro de abertura"""
        mock_device = Mock()
        mock_device.open.side_effect = USBOpenError("Device not found")
        mock_usb_class.return_value = mock_device
        
        args = Mock()
        args.index = 0
        
        result = cmd_info(args)
        assert result == 2
        mock_print.assert_called_with("Erro: Device not found")


class TestCmdRead:
    """Testes para comando read"""
    
    @patch('src.cli.Inline6USB')
    @patch('builtins.print')
    def test_read_with_data(self, mock_print, mock_usb_class):
        """Teste de leitura com dados"""
        mock_device = Mock()
        mock_device.bulk_read.return_value = b'\x01\x02\x03\x04'
        mock_usb_class.return_value = mock_device
        
        args = Mock()
        args.index = 0
        args.size = 512
        args.timeout = 200
        
        result = cmd_read(args)
        assert result == 0
        mock_device.bulk_read.assert_called_once_with(size=512, timeout_ms=200)
        mock_print.assert_called_with("Recebidos 4 bytes: 01 02 03 04")
    
    @patch('src.cli.Inline6USB')
    @patch('builtins.print')
    def test_read_no_data(self, mock_print, mock_usb_class):
        """Teste de leitura sem dados (timeout)"""
        mock_device = Mock()
        mock_device.bulk_read.return_value = b''
        mock_usb_class.return_value = mock_device
        
        args = Mock()
        args.index = 0
        args.size = 512
        args.timeout = 200
        
        result = cmd_read(args)
        assert result == 0
        mock_print.assert_called_with("Sem dados (timeout).")
    
    @patch('src.cli.Inline6USB')
    @patch('builtins.print')
    def test_read_usb_error(self, mock_print, mock_usb_class):
        """Teste de leitura com erro USB"""
        mock_device = Mock()
        mock_device.open.side_effect = USBTransferError("Transfer failed")
        mock_usb_class.return_value = mock_device
        
        args = Mock()
        args.index = 0
        args.size = 512
        args.timeout = 200
        
        result = cmd_read(args)
        assert result == 3
        mock_print.assert_called_with("Erro: Transfer failed")


class TestCmdLoopRead:
    """Testes para comando loop-read"""
    
    @patch('src.cli.Inline6USB')
    @patch('builtins.print')
    def test_loop_read_keyboard_interrupt(self, mock_print, mock_usb_class):
        """Teste de loop read com KeyboardInterrupt"""
        mock_device = Mock()
        mock_device.bulk_read.side_effect = KeyboardInterrupt()
        mock_usb_class.return_value = mock_device
        
        args = Mock()
        args.index = 0
        args.size = 64
        args.timeout = 100
        
        result = cmd_loop_read(args)
        assert result == 0
        mock_print.assert_called_with("\nEncerrado pelo usuario.")
        mock_device.close.assert_called()
    
    @patch('src.cli.Inline6USB')
    @patch('builtins.print')
    def test_loop_read_usb_error(self, mock_print, mock_usb_class):
        """Teste de loop read com erro USB"""
        mock_device = Mock()
        mock_device.open.side_effect = USBOpenError("Device not found")
        mock_usb_class.return_value = mock_device
        
        args = Mock()
        args.index = 0
        args.size = 64
        args.timeout = 100
        
        result = cmd_loop_read(args)
        assert result == 4
        mock_print.assert_called_with("Erro: Device not found")


class TestCmdWrite:
    """Testes para comando write"""
    
    @patch('src.cli.Inline6USB')
    @patch('builtins.print')
    def test_write_success(self, mock_print, mock_usb_class):
        """Teste de escrita bem-sucedida"""
        mock_device = Mock()
        mock_device.bulk_write.return_value = 4
        mock_usb_class.return_value = mock_device
        
        args = Mock()
        args.index = 0
        args.hex = "01 02 03 04"
        args.timeout = 200
        
        result = cmd_write(args)
        assert result == 0
        mock_device.bulk_write.assert_called_once_with(b'\x01\x02\x03\x04', timeout_ms=200)
        mock_print.assert_called_with("Enviados 4 bytes.")
    
    @patch('builtins.print')
    def test_write_invalid_hex(self, mock_print):
        """Teste de escrita com hex inválido"""
        args = Mock()
        args.hex = "INVALID"
        
        result = cmd_write(args)
        assert result == 5
        mock_print.assert_called()
        assert "HEX invalido" in str(mock_print.call_args[0][0])
    
    @patch('src.cli.Inline6USB')
    @patch('builtins.print')
    def test_write_usb_error(self, mock_print, mock_usb_class):
        """Teste de escrita com erro USB"""
        mock_device = Mock()
        mock_device.open.side_effect = USBTransferError("Write failed")
        mock_usb_class.return_value = mock_device
        
        args = Mock()
        args.index = 0
        args.hex = "01 02"
        args.timeout = 200
        
        result = cmd_write(args)
        assert result == 6
        mock_print.assert_called_with("Erro: Write failed")


class TestMain:
    """Testes para função main"""
    
    @patch('sys.argv', ['cli.py', 'list'])
    @patch('src.cli.cmd_list')
    def test_main_list_command(self, mock_cmd_list):
        """Teste do main com comando list"""
        mock_cmd_list.return_value = 0
        
        with pytest.raises(SystemExit) as exc_info:
            main()
        
        assert exc_info.value.code == 0
        mock_cmd_list.assert_called_once()
    
    @patch('sys.argv', ['cli.py', 'info', '--index', '1'])
    @patch('src.cli.cmd_info')
    def test_main_info_command_with_args(self, mock_cmd_info):
        """Teste do main com comando info e argumentos"""
        mock_cmd_info.return_value = 0
        
        with pytest.raises(SystemExit) as exc_info:
            main()
        
        assert exc_info.value.code == 0
        mock_cmd_info.assert_called_once()
    
    @patch('sys.argv', ['cli.py', 'read', '--size', '1024', '--timeout', '500'])
    @patch('src.cli.cmd_read')
    def test_main_read_command_with_args(self, mock_cmd_read):
        """Teste do main com comando read e argumentos"""
        mock_cmd_read.return_value = 0
        
        with pytest.raises(SystemExit) as exc_info:
            main()
        
        assert exc_info.value.code == 0
        mock_cmd_read.assert_called_once()
    
    @patch('sys.argv', ['cli.py', 'write', '--hex', '01 02 03'])
    @patch('src.cli.cmd_write')
    def test_main_write_command(self, mock_cmd_write):
        """Teste do main com comando write"""
        mock_cmd_write.return_value = 0
        
        with pytest.raises(SystemExit) as exc_info:
            main()
        
        assert exc_info.value.code == 0
        mock_cmd_write.assert_called_once()
    
    @patch('sys.argv', ['cli.py'])
    def test_main_no_command(self):
        """Teste do main sem comando (deve dar erro)"""
        with pytest.raises(SystemExit) as exc_info:
            main()
        
        # argparse sai com código 2 para argumentos inválidos
        assert exc_info.value.code == 2
    
    @patch('sys.argv', ['cli.py', '--help'])
    def test_main_help(self):
        """Teste do main com --help"""
        with pytest.raises(SystemExit) as exc_info:
            main()
        
        # --help sai com código 0
        assert exc_info.value.code == 0


class TestArgumentParsing:
    """Testes específicos de parsing de argumentos"""
    
    @patch('sys.argv', ['cli.py', 'loop-read', '--index', '2', '--size', '128', '--timeout', '50'])
    @patch('src.cli.cmd_loop_read')
    def test_loop_read_all_args(self, mock_cmd_loop_read):
        """Teste de parsing completo do loop-read"""
        mock_cmd_loop_read.return_value = 0
        
        with pytest.raises(SystemExit):
            main()
        
        # Verifica se os argumentos foram passados corretamente
        args = mock_cmd_loop_read.call_args[0][0]
        assert args.index == 2
        assert args.size == 128
        assert args.timeout == 50
    
    @patch('sys.argv', ['cli.py', 'write', '--hex', 'AABBCC', '--index', '1', '--timeout', '1000'])
    @patch('src.cli.cmd_write')
    def test_write_all_args(self, mock_cmd_write):
        """Teste de parsing completo do write"""
        mock_cmd_write.return_value = 0
        
        with pytest.raises(SystemExit):
            main()
        
        args = mock_cmd_write.call_args[0][0]
        assert args.hex == 'AABBCC'
        assert args.index == 1
        assert args.timeout == 1000