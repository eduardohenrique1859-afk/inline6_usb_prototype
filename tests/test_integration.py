"""Testes de integração e cenários end-to-end"""
import pytest
from unittest.mock import Mock, patch, MagicMock
import usb.core
from src.inline6_usb import Inline6USB, USBOpenError, USBTransferError
from src.cli import main
import sys
from io import StringIO


class TestIntegrationScenarios:
    """Testes de integração para cenários realistas"""
    
    def create_full_mock_device(self, has_bulk_endpoints=True, has_intr_endpoints=False):
        """Cria um mock device completo para testes de integração"""
        # Mock do dispositivo USB
        mock_usb_device = Mock()
        mock_usb_device.idVendor = 0x0AFE
        mock_usb_device.idProduct = 0x0004
        mock_usb_device.iManufacturer = 1
        mock_usb_device.iProduct = 2
        mock_usb_device.iSerialNumber = 3
        mock_usb_device.bus = 1
        mock_usb_device.address = 5
        
        # Mock da configuração
        mock_config = Mock()
        mock_usb_device.get_active_configuration.return_value = mock_config
        
        # Mock da interface
        mock_interface = Mock()
        mock_interface.bInterfaceNumber = 0
        mock_config.__iter__ = Mock(return_value=iter([mock_interface]))
        
        # Mock dos endpoints
        endpoints = []
        if has_bulk_endpoints:
            # Endpoint BULK IN
            ep_in = Mock()
            ep_in.bEndpointAddress = 0x81
            ep_in.bmAttributes = 2  # BULK
            endpoints.append(ep_in)
            
            # Endpoint BULK OUT
            ep_out = Mock()
            ep_out.bEndpointAddress = 0x02
            ep_out.bmAttributes = 2  # BULK
            endpoints.append(ep_out)
        
        if has_intr_endpoints:
            # Endpoint INTERRUPT IN
            ep_intr = Mock()
            ep_intr.bEndpointAddress = 0x83
            ep_intr.bmAttributes = 3  # INTERRUPT
            endpoints.append(ep_intr)
        
        mock_interface.__iter__ = Mock(return_value=iter(endpoints))
        
        return mock_usb_device, mock_config, mock_interface
    
    @patch('usb.core.find')
    @patch('usb.util.get_string')
    @patch('usb.util.claim_interface')
    @patch('usb.util.endpoint_type')
    @patch('usb.util.endpoint_direction')
    def test_complete_device_lifecycle(self, mock_endpoint_direction, mock_endpoint_type,
                                     mock_claim_interface, mock_get_string, mock_find):
        """Teste completo do ciclo de vida do dispositivo"""
        # Setup mocks
        mock_device, mock_config, mock_interface = self.create_full_mock_device()
        mock_find.return_value = [mock_device]
        mock_get_string.side_effect = lambda dev, idx: {1: "Cummins", 2: "INLINE6", 3: "SN123456"}[idx]
        
        # Mock endpoint type/direction
        mock_endpoint_type.side_effect = lambda attr: 2 if attr == 2 else 3  # BULK=2, INTR=3
        mock_endpoint_direction.side_effect = lambda addr: 1 if addr & 0x80 else 0  # IN=1, OUT=0
        
        # Test discovery
        devices = Inline6USB.discover()
        assert len(devices) == 1
        assert devices[0]['manufacturer'] == "Cummins"
        
        # Test device opening and operations
        device = Inline6USB()
        # Mock dos endpoints para evitar o erro de identificação
        with patch('usb.util.ENDPOINT_TYPE_BULK', 2), \
             patch('usb.util.ENDPOINT_TYPE_INTR', 3), \
             patch('usb.util.ENDPOINT_IN', 1), \
             patch('usb.util.ENDPOINT_OUT', 0):
            device.open(index=0)
        
        # Verify device is properly configured
        assert device.dev is not None
        assert device.endpoints is not None
        assert device.endpoints.bulk_in == 0x81
        assert device.endpoints.bulk_out == 0x02
        
        # Test info retrieval
        info = device.get_info()
        assert info['manufacturer'] == "Cummins"
        assert info['product'] == "INLINE6"
        assert info['serial'] == "SN123456"
        
        # Test write operation
        mock_device.write.return_value = 4
        result = device.bulk_write(b"test")
        assert result == 4
        mock_device.write.assert_called_with(0x02, b"test", timeout=200)
        
        # Test read operation
        mock_device.read.return_value = b"response"
        result = device.bulk_read(size=64, timeout_ms=100)
        assert result == b"response"
        mock_device.read.assert_called_with(0x81, 64, timeout=100)
        
        # Test cleanup
        device.close()
        assert device.dev is None
    
    @patch('usb.core.find')
    def test_no_device_scenario(self, mock_find):
        """Teste do cenário sem dispositivos"""
        mock_find.return_value = []
        
        # Discovery deve retornar lista vazia
        devices = Inline6USB.discover()
        assert devices == []
        
        # Open deve falhar
        device = Inline6USB()
        with pytest.raises(USBOpenError, match="nao encontrado"):
            device.open()
    
    @patch('usb.core.find')
    @patch('usb.util.claim_interface')
    def test_interface_claim_failure_scenario(self, mock_claim_interface, mock_find):
        """Teste do cenário onde claim da interface falha"""
        mock_device, _, _ = self.create_full_mock_device()
        mock_find.return_value = [mock_device]
        mock_claim_interface.side_effect = usb.core.USBError("Access denied")
        
        device = Inline6USB()
        with pytest.raises(USBOpenError, match="endpoints adequados"):
            device.open()
    
    @patch('usb.core.find')
    @patch('usb.util.get_string')
    def test_string_descriptor_failures(self, mock_get_string, mock_find):
        """Teste com falhas nos descritores de string"""
        mock_device, _, _ = self.create_full_mock_device()
        mock_find.return_value = [mock_device]
        mock_get_string.side_effect = usb.core.USBError("String descriptor error")
        
        # Discovery deve continuar mesmo com erro nas strings
        devices = Inline6USB.discover()
        assert len(devices) == 1
        assert devices[0]['manufacturer'] is None
        assert devices[0]['product'] is None
        assert devices[0]['serial'] is None
    
    @patch('usb.core.find')
    @patch('usb.util.claim_interface')
    @patch('usb.util.endpoint_type')
    @patch('usb.util.endpoint_direction')
    def test_interrupt_only_endpoints(self, mock_endpoint_direction, mock_endpoint_type,
                                    mock_claim_interface, mock_find):
        """Teste com apenas endpoints interrupt (sem bulk)"""
        mock_device, _, _ = self.create_full_mock_device(has_bulk_endpoints=False, 
                                                        has_intr_endpoints=True)
        mock_find.return_value = [mock_device]
        mock_endpoint_type.return_value = 3  # INTERRUPT
        mock_endpoint_direction.return_value = 1  # IN
        
        device = Inline6USB()
        device.open()
        
        # Deve usar endpoint interrupt para leitura
        assert device.endpoints.intr_in == 0x83
        assert device.endpoints.bulk_in is None
        
        # Read deve funcionar com endpoint interrupt
        mock_device.read.return_value = b"intr_data"
        result = device.bulk_read()
        assert result == b"intr_data"
        mock_device.read.assert_called_with(0x83, 512, timeout=200)


class TestCLIIntegration:
    """Testes de integração do CLI"""
    
    @patch('src.cli.Inline6USB')
    @patch('sys.argv', ['cli.py', 'list'])
    def test_cli_list_integration(self, mock_usb_class):
        """Teste de integração do comando list"""
        mock_usb_class.discover.return_value = [
            {
                'bus': 1, 'address': 5,
                'idVendor': 0x0AFE, 'idProduct': 0x0004,
                'manufacturer': 'Cummins', 'product': 'INLINE6', 'serial': '123'
            }
        ]
        
        # Capture stdout
        old_stdout = sys.stdout
        sys.stdout = captured_output = StringIO()
        
        try:
            with pytest.raises(SystemExit) as exc_info:
                main()
            
            assert exc_info.value.code == 0
            output = captured_output.getvalue()
            assert "[0]" in output
            assert "VID=0x0AFE" in output
            assert "PID=0x0004" in output
            assert "Cummins" in output
        finally:
            sys.stdout = old_stdout
    
    @patch('src.cli.Inline6USB')
    @patch('sys.argv', ['cli.py', 'info', '--index', '0'])
    def test_cli_info_integration(self, mock_usb_class):
        """Teste de integração do comando info"""
        mock_device = Mock()
        mock_device.get_info.return_value = {
            'vendor_id': 0x0AFE,
            'product_id': 0x0004,
            'manufacturer': 'Cummins',
            'product': 'INLINE6',
            'endpoints': 'EndpointPair(...)'
        }
        mock_usb_class.return_value = mock_device
        
        old_stdout = sys.stdout
        sys.stdout = captured_output = StringIO()
        
        try:
            with pytest.raises(SystemExit) as exc_info:
                main()
            
            assert exc_info.value.code == 0
            output = captured_output.getvalue()
            assert "Dispositivo:" in output
            assert "vendor_id: 2814" in output  # 0x0AFE = 2814
            assert "Cummins" in output
        finally:
            sys.stdout = old_stdout
    
    @patch('src.cli.Inline6USB')
    @patch('sys.argv', ['cli.py', 'read', '--size', '64', '--timeout', '100'])
    def test_cli_read_integration(self, mock_usb_class):
        """Teste de integração do comando read"""
        mock_device = Mock()
        mock_device.bulk_read.return_value = b'\xAA\xBB\xCC\xDD'
        mock_usb_class.return_value = mock_device
        
        old_stdout = sys.stdout
        sys.stdout = captured_output = StringIO()
        
        try:
            with pytest.raises(SystemExit) as exc_info:
                main()
            
            assert exc_info.value.code == 0
            output = captured_output.getvalue()
            assert "Recebidos 4 bytes:" in output
            assert "aa bb cc dd" in output
        finally:
            sys.stdout = old_stdout
    
    @patch('src.cli.Inline6USB')
    @patch('sys.argv', ['cli.py', 'write', '--hex', 'AA BB CC DD'])
    def test_cli_write_integration(self, mock_usb_class):
        """Teste de integração do comando write"""
        mock_device = Mock()
        mock_device.bulk_write.return_value = 4
        mock_usb_class.return_value = mock_device
        
        old_stdout = sys.stdout
        sys.stdout = captured_output = StringIO()
        
        try:
            with pytest.raises(SystemExit) as exc_info:
                main()
            
            assert exc_info.value.code == 0
            output = captured_output.getvalue()
            assert "Enviados 4 bytes." in output
            
            # Verifica se os dados foram convertidos corretamente
            call_args = mock_device.bulk_write.call_args
            assert call_args[0][0] == b'\xAA\xBB\xCC\xDD'
        finally:
            sys.stdout = old_stdout


class TestErrorHandling:
    """Testes de tratamento de erros em cenários de integração"""
    
    @patch('src.cli.Inline6USB')
    @patch('sys.argv', ['cli.py', 'info'])
    def test_cli_device_not_found_error(self, mock_usb_class):
        """Teste de erro quando dispositivo não é encontrado"""
        mock_device = Mock()
        mock_device.open.side_effect = USBOpenError("INLINE6 não encontrado")
        mock_usb_class.return_value = mock_device
        
        old_stdout = sys.stdout
        sys.stdout = captured_output = StringIO()
        
        try:
            with pytest.raises(SystemExit) as exc_info:
                main()
            
            assert exc_info.value.code == 2
            output = captured_output.getvalue()
            assert "Erro: INLINE6 não encontrado" in output
        finally:
            sys.stdout = old_stdout
    
    @patch('src.cli.Inline6USB')
    @patch('sys.argv', ['cli.py', 'read'])
    def test_cli_transfer_error(self, mock_usb_class):
        """Teste de erro de transferência USB"""
        mock_device = Mock()
        mock_device.bulk_read.side_effect = USBTransferError("Transfer timeout")
        mock_usb_class.return_value = mock_device
        
        old_stdout = sys.stdout
        sys.stdout = captured_output = StringIO()
        
        try:
            with pytest.raises(SystemExit) as exc_info:
                main()
            
            assert exc_info.value.code == 3
            output = captured_output.getvalue()
            assert "Erro: Transfer timeout" in output
        finally:
            sys.stdout = old_stdout


class TestEdgeCases:
    """Testes de casos extremos"""
    
    def test_empty_hex_string(self):
        """Teste com string hex vazia no CLI"""
        from src.cli import _hex_to_bytes
        result = _hex_to_bytes("")
        assert result == b''
    
    def test_whitespace_only_hex_string(self):
        """Teste com string hex só com espaços"""
        from src.cli import _hex_to_bytes
        result = _hex_to_bytes("   \t\n  ")
        assert result == b''
    
    @patch('usb.core.find')
    def test_device_with_no_interfaces(self, mock_find):
        """Teste com dispositivo sem interfaces válidas"""
        mock_device = Mock()
        mock_config = Mock()
        mock_config.__iter__ = Mock(return_value=iter([]))  # Sem interfaces
        mock_device.get_active_configuration.return_value = mock_config
        mock_find.return_value = [mock_device]
        
        device = Inline6USB()
        with pytest.raises(USBOpenError, match="endpoints adequados"):
            device.open()
    
    @patch('usb.core.find')
    @patch('usb.util.claim_interface')
    @patch('usb.util.endpoint_type')
    def test_interface_with_no_endpoints(self, mock_endpoint_type, mock_claim_interface, mock_find):
        """Teste com interface sem endpoints"""
        mock_device = Mock()
        mock_config = Mock()
        mock_interface = Mock()
        mock_interface.bInterfaceNumber = 0
        mock_interface.__iter__ = Mock(return_value=iter([]))  # Sem endpoints
        mock_config.__iter__ = Mock(return_value=iter([mock_interface]))
        mock_device.get_active_configuration.return_value = mock_config
        mock_find.return_value = [mock_device]
        
        device = Inline6USB()
        with pytest.raises(USBOpenError, match="endpoints adequados"):
            device.open()