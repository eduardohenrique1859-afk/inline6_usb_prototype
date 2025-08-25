"""Testes rigorosos para módulo inline6_usb.py"""
import pytest
from unittest.mock import Mock, MagicMock, patch
import usb.core
import usb.util
from src.inline6_usb import (
    Inline6USB, EndpointPair, USBOpenError, USBTransferError,
    INLINE6_VID, INLINE6_PID, DEFAULT_TIMEOUT_MS
)


class TestEndpointPair:
    """Testes para classe EndpointPair"""
    
    def test_init(self):
        """Teste de inicialização do EndpointPair"""
        ep = EndpointPair(0, 0x81, 0x02, 0x83, 0x04)
        assert ep.interface_number == 0
        assert ep.bulk_in == 0x81
        assert ep.bulk_out == 0x02
        assert ep.intr_in == 0x83
        assert ep.intr_out == 0x04
    
    def test_init_with_none(self):
        """Teste com valores None"""
        ep = EndpointPair(1, None, 0x02, None, None)
        assert ep.interface_number == 1
        assert ep.bulk_in is None
        assert ep.bulk_out == 0x02
        assert ep.intr_in is None
        assert ep.intr_out is None
    
    def test_repr(self):
        """Teste da representação string"""
        ep = EndpointPair(0, 0x81, 0x02, None, None)
        repr_str = repr(ep)
        assert "EndpointPair" in repr_str
        assert "intf=0" in repr_str
        assert "bulk_in=0x81" in repr_str
        assert "bulk_out=0x02" in repr_str


class TestInline6USB:
    """Testes para classe Inline6USB"""
    
    def test_init_default(self):
        """Teste de inicialização com valores padrão"""
        device = Inline6USB()
        assert device.vid == INLINE6_VID
        assert device.pid == INLINE6_PID
        assert device.dev is None
        assert device.cfg is None
        assert device.claimed_interfaces == []
        assert device.endpoints is None
    
    def test_init_custom_vid_pid(self):
        """Teste com VID/PID customizados"""
        device = Inline6USB(vid=0x1234, pid=0x5678)
        assert device.vid == 0x1234
        assert device.pid == 0x5678
    
    @patch('usb.core.find')
    def test_discover_empty(self, mock_find):
        """Teste de descoberta sem dispositivos"""
        mock_find.return_value = []
        devices = Inline6USB.discover()
        assert devices == []
    
    @patch('usb.core.find')
    @patch('usb.util.get_string')
    def test_discover_with_devices(self, mock_get_string, mock_find):
        """Teste de descoberta com dispositivos"""
        # Mock device
        mock_dev = Mock()
        mock_dev.bus = 1
        mock_dev.address = 5
        mock_dev.idVendor = INLINE6_VID
        mock_dev.idProduct = INLINE6_PID
        mock_dev.iManufacturer = 1
        mock_dev.iProduct = 2
        mock_dev.iSerialNumber = 3
        
        mock_find.return_value = [mock_dev]
        mock_get_string.side_effect = lambda dev, idx: f"string_{idx}"
        
        devices = Inline6USB.discover()
        assert len(devices) == 1
        dev_info = devices[0]
        assert dev_info['bus'] == 1
        assert dev_info['address'] == 5
        assert dev_info['idVendor'] == INLINE6_VID
        assert dev_info['idProduct'] == INLINE6_PID
        assert dev_info['manufacturer'] == 'string_1'
        assert dev_info['product'] == 'string_2'
        assert dev_info['serial'] == 'string_3'
    
    @patch('usb.core.find')
    @patch('usb.util.get_string')
    def test_discover_string_exception(self, mock_get_string, mock_find):
        """Teste com exceção ao obter strings"""
        mock_dev = Mock()
        mock_dev.bus = 1
        mock_dev.address = 5
        mock_dev.idVendor = INLINE6_VID
        mock_dev.idProduct = INLINE6_PID
        mock_dev.iManufacturer = 1
        mock_dev.iProduct = 2
        mock_dev.iSerialNumber = 3
        
        mock_find.return_value = [mock_dev]
        mock_get_string.side_effect = Exception("USB Error")
        
        devices = Inline6USB.discover()
        assert len(devices) == 1
        dev_info = devices[0]
        assert dev_info['manufacturer'] is None
        assert dev_info['product'] is None
        assert dev_info['serial'] is None
    
    def test_open_no_devices(self):
        """Teste de abertura sem dispositivos"""
        with patch('usb.core.find') as mock_find:
            mock_find.return_value = []
            device = Inline6USB()
            with pytest.raises(USBOpenError, match="INLINE6 nao encontrado"):
                device.open()
    
    def test_open_invalid_index(self):
        """Teste com índice inválido"""
        with patch('usb.core.find') as mock_find:
            mock_find.return_value = [Mock()]  # Um dispositivo
            device = Inline6USB()
            with pytest.raises(USBOpenError, match="Indice 5 invalido"):
                device.open(index=5)
    
    @patch('usb.core.find')
    def test_open_set_configuration_error(self, mock_find):
        """Teste quando set_configuration falha"""
        mock_dev = Mock()
        mock_dev.set_configuration.side_effect = usb.core.USBError("Already configured")
        # Mock da configuração que é iterável mas vazia
        mock_cfg = Mock()
        mock_cfg.__iter__ = Mock(return_value=iter([]))  # Configuração vazia
        mock_dev.get_active_configuration.return_value = mock_cfg
        mock_find.return_value = [mock_dev]
        
        device = Inline6USB()
        # Deve continuar mesmo com erro na configuração
        with pytest.raises(USBOpenError, match="endpoints adequados"):
            device.open()
    
    def test_get_info_device_not_open(self):
        """Teste de get_info sem dispositivo aberto"""
        device = Inline6USB()
        with pytest.raises(USBOpenError, match="Dispositivo nao aberto"):
            device.get_info()
    
    def test_bulk_write_no_device(self):
        """Teste de escrita sem dispositivo"""
        device = Inline6USB()
        with pytest.raises(USBTransferError, match="BULK OUT nao disponivel"):
            device.bulk_write(b"test")
    
    def test_bulk_read_no_device(self):
        """Teste de leitura sem dispositivo"""
        device = Inline6USB()
        with pytest.raises(USBTransferError, match="leitura.*nao disponivel"):
            device.bulk_read()
    
    def test_context_manager(self):
        """Teste do context manager (__enter__ e __exit__)"""
        device = Inline6USB()
        with device as ctx_device:
            assert ctx_device is device
        # close() deve ter sido chamado automaticamente
    
    def test_close_without_device(self):
        """Teste de close sem dispositivo aberto"""
        device = Inline6USB()
        # Não deve dar erro
        device.close()
        assert device.dev is None
    
    @patch('usb.util.release_interface')
    @patch('usb.util.dispose_resources')
    def test_close_with_device(self, mock_dispose, mock_release):
        """Teste de close com dispositivo"""
        device = Inline6USB()
        device.dev = Mock()
        device.claimed_interfaces = [0, 1]
        
        device.close()
        
        assert mock_release.call_count == 2
        mock_dispose.assert_called_once()
        assert device.dev is None
        assert device.claimed_interfaces == []
    
    @patch('usb.util.release_interface')
    @patch('usb.util.dispose_resources')
    def test_close_with_exceptions(self, mock_dispose, mock_release):
        """Teste de close com exceções (deve continuar)"""
        device = Inline6USB()
        device.dev = Mock()
        device.claimed_interfaces = [0]
        
        mock_release.side_effect = Exception("Release failed")
        mock_dispose.side_effect = Exception("Dispose failed")
        
        # Não deve propagar exceções
        device.close()
        assert device.dev is None


class TestUSBTransfers:
    """Testes de transferências USB (com mocks mais elaborados)"""
    
    def create_mock_device_with_endpoints(self):
        """Cria um mock device com endpoints configurados"""
        device = Inline6USB()
        device.dev = Mock()
        device.endpoints = EndpointPair(0, 0x81, 0x02, None, None)
        return device
    
    def test_bulk_write_success(self):
        """Teste de escrita bem-sucedida"""
        device = self.create_mock_device_with_endpoints()
        device.dev.write.return_value = 4
        
        result = device.bulk_write(b"test")
        assert result == 4
        device.dev.write.assert_called_once_with(0x02, b"test", timeout=DEFAULT_TIMEOUT_MS)
    
    def test_bulk_write_usb_error(self):
        """Teste de escrita com erro USB"""
        device = self.create_mock_device_with_endpoints()
        device.dev.write.side_effect = usb.core.USBError("Write failed")
        
        with pytest.raises(USBTransferError, match="bulk_write"):
            device.bulk_write(b"test")
    
    def test_bulk_read_success(self):
        """Teste de leitura bem-sucedida"""
        device = self.create_mock_device_with_endpoints()
        device.dev.read.return_value = b"response"
        
        result = device.bulk_read()
        assert result == b"response"
        device.dev.read.assert_called_once_with(0x81, 512, timeout=DEFAULT_TIMEOUT_MS)
    
    def test_bulk_read_timeout(self):
        """Teste de leitura com timeout (deve retornar vazio)"""
        device = self.create_mock_device_with_endpoints()
        usb_error = usb.core.USBError("Operation timed out")
        usb_error.errno = None
        device.dev.read.side_effect = usb_error
        
        result = device.bulk_read()
        assert result == b""
    
    def test_bulk_read_other_usb_error(self):
        """Teste de leitura com erro USB não-timeout"""
        device = self.create_mock_device_with_endpoints()
        device.dev.read.side_effect = usb.core.USBError("Device disconnected")
        
        with pytest.raises(USBTransferError, match="bulk_read"):
            device.bulk_read()
    
    def test_bulk_read_with_interrupt_endpoint(self):
        """Teste de leitura usando endpoint interrupt quando bulk não existe"""
        device = Inline6USB()
        device.dev = Mock()
        device.endpoints = EndpointPair(0, None, None, 0x83, None)  # Só interrupt
        device.dev.read.return_value = b"interrupt_data"
        
        result = device.bulk_read()
        assert result == b"interrupt_data"
        device.dev.read.assert_called_once_with(0x83, 512, timeout=DEFAULT_TIMEOUT_MS)
    
    def test_bulk_write_no_bulk_out(self):
        """Teste de escrita sem endpoint bulk out"""
        device = Inline6USB()
        device.dev = Mock()
        device.endpoints = EndpointPair(0, 0x81, None, None, None)  # Sem bulk out
        
        with pytest.raises(USBTransferError, match="BULK OUT nao disponivel"):
            device.bulk_write(b"test")


class TestConstants:
    """Testes das constantes"""
    
    def test_constants_values(self):
        """Verifica valores das constantes"""
        assert INLINE6_VID == 0x0AFE
        assert INLINE6_PID == 0x0004
        assert DEFAULT_TIMEOUT_MS == 200