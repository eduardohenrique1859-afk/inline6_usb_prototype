import usb.core
import usb.util
import threading
import time
from typing import Optional, List, Dict, Tuple
from .util import get_logger

LOGGER = get_logger("inline6.usb")

INLINE6_VID = 0x0AFE  # Cummins
INLINE6_PID = 0x0004  # INLINE6 (conforme an�lise de driver)
DEFAULT_TIMEOUT_MS = 200

class USBOpenError(Exception):
    """Erro ao abrir/configurar dispositivo USB"""
    pass

class USBTransferError(Exception):
    """Erro durante transferencia de dados USB"""
    pass

class EndpointPair:
    """Representa endpoints de uma interface USB"""
    def __init__(self, interface_number: int, bulk_in: Optional[int], bulk_out: Optional[int],
                 intr_in: Optional[int], intr_out: Optional[int]):
        self.interface_number = interface_number
        self.bulk_in = bulk_in
        self.bulk_out = bulk_out
        self.intr_in = intr_in
        self.intr_out = intr_out

    def __repr__(self) -> str:
        return (f"EndpointPair(intf={self.interface_number}, "
                f"bulk_in=0x{(self.bulk_in or 0):02X}, bulk_out=0x{(self.bulk_out or 0):02X}, "
                f"intr_in=0x{(self.intr_in or 0):02X}, intr_out=0x{(self.intr_out or 0):02X})")


class Inline6USB:
    """Classe principal para comunica��o com Cummins INLINE6 via USB"""
    
    def __init__(self, vid: int = INLINE6_VID, pid: int = INLINE6_PID):
        self.vid = vid
        self.pid = pid
        self.dev: Optional[usb.core.Device] = None
        self.cfg = None
        self.claimed_interfaces: List[int] = []
        self.endpoints: Optional[EndpointPair] = None

    @staticmethod
    def discover(vid: int = INLINE6_VID, pid: int = INLINE6_PID) -> List[Dict]:
        """Descobre todos os dispositivos INLINE6 conectados"""
        devices = list(usb.core.find(find_all=True, idVendor=vid, idProduct=pid))
        found = []
        for d in devices:
            try:
                m = usb.util.get_string(d, d.iManufacturer) if d.iManufacturer else None
            except Exception:
                m = None
            try:
                p = usb.util.get_string(d, d.iProduct) if d.iProduct else None
            except Exception:
                p = None
            try:
                s = usb.util.get_string(d, d.iSerialNumber) if d.iSerialNumber else None
            except Exception:
                s = None
            found.append({
                "bus": getattr(d, "bus", None),
                "address": getattr(d, "address", None),
                "idVendor": d.idVendor,
                "idProduct": d.idProduct,
                "manufacturer": m,
                "product": p,
                "serial": s,
            })
        return found

    def _detach_kernel(self, interface_number: int):
        """Desanexa driver do kernel da interface"""
        try:
            if self.dev.is_kernel_driver_active(interface_number):
                LOGGER.debug("Detach kernel driver from interface %d", interface_number)
                self.dev.detach_kernel_driver(interface_number)
        except (NotImplementedError, usb.core.USBError):
            # Some backends or permissions won't allow this; continue.
            pass

    def _claim_interface(self, interface_number: int):
        """Reclama uma interface USB"""
        self._detach_kernel(interface_number)
        usb.util.claim_interface(self.dev, interface_number)
        self.claimed_interfaces.append(interface_number)

    def open(self, index: int = 0, timeout_ms: int = DEFAULT_TIMEOUT_MS):
        """Abre e configura o dispositivo INLINE6"""
        devices = list(usb.core.find(find_all=True, idVendor=self.vid, idProduct=self.pid))
        if not devices:
            raise USBOpenError(f"INLINE6 nao encontrado (VID=0x{self.vid:04X}, PID=0x{self.pid:04X}). "
                               "Verifique regras udev e permissoes.")
        if index < 0 or index >= len(devices):
            raise USBOpenError(f"Indice {index} invalido. Encontrados {len(devices)} dispositivo(s).")
        self.dev = devices[index]

        # Set and read active configuration
        try:
            self.dev.set_configuration()
        except usb.core.USBError as e:
            # Se j� configurado, ignore
            LOGGER.debug("set_configuration falhou (ok se j� ativo): %s", e)

        self.cfg = self.dev.get_active_configuration()

        # Varre interfaces e identifica endpoints
        best_pair = None
        for intf in self.cfg:
            intf_num = intf.bInterfaceNumber
            try:
                self._claim_interface(intf_num)
            except usb.core.USBError as e:
                LOGGER.debug("Nao foi possivel claim interface %d: %s", intf_num, e)
                continue

            bulk_in = bulk_out = intr_in = intr_out = None
            for ep in intf:
                ep_addr = ep.bEndpointAddress
                ep_type = usb.util.endpoint_type(ep.bmAttributes)
                direction_in = usb.util.endpoint_direction(ep_addr) == usb.util.ENDPOINT_IN

                if ep_type == usb.util.ENDPOINT_TYPE_BULK:
                    if direction_in:
                        bulk_in = ep_addr
                    else:
                        bulk_out = ep_addr
                elif ep_type == usb.util.ENDPOINT_TYPE_INTR:
                    if direction_in:
                        intr_in = ep_addr
                    else:
                        intr_out = ep_addr

            pair = EndpointPair(intf_num, bulk_in, bulk_out, intr_in, intr_out)
            LOGGER.debug("Interface %d endpoints: %s", intf_num, pair)

            # Preferir interface com par bulk IN/OUT
            if bulk_in and bulk_out:
                best_pair = pair
                break
            # Fallback: aceitar interface com pelo menos bulk_in para leitura
            if not best_pair and (bulk_in or intr_in):
                best_pair = pair

        if not best_pair:
            raise USBOpenError("Nao foi possivel identificar endpoints adequados (bulk/interrupt).")

        self.endpoints = best_pair
        LOGGER.info("Dispositivo aberto com %s", self.endpoints)

    def get_info(self) -> Dict:
        """Retorna informacoes detalhadas do dispositivo"""
        if not self.dev:
            raise USBOpenError("Dispositivo nao aberto.")
        try:
            manufacturer = usb.util.get_string(self.dev, self.dev.iManufacturer) if self.dev.iManufacturer else None
        except Exception:
            manufacturer = None
        try:
            product = usb.util.get_string(self.dev, self.dev.iProduct) if self.dev.iProduct else None
        except Exception:
            product = None
        try:
            serial = usb.util.get_string(self.dev, self.dev.iSerialNumber) if self.dev.iSerialNumber else None
        except Exception:
            serial = None

        return {
            "vendor_id": self.dev.idVendor,
            "product_id": self.dev.idProduct,
            "manufacturer": manufacturer,
            "product": product,
            "serial": serial,
            "endpoints": repr(self.endpoints) if self.endpoints else None,
        }

    def bulk_write(self, data: bytes, timeout_ms: int = DEFAULT_TIMEOUT_MS) -> int:
        """Escreve dados no endpoint BULK OUT"""
        if not (self.dev and self.endpoints and self.endpoints.bulk_out):
            raise USBTransferError("Endpoint BULK OUT nao disponivel.")
        try:
            written = self.dev.write(self.endpoints.bulk_out, data, timeout=timeout_ms)
            LOGGER.debug("bulk_write %d bytes", written)
            return written
        except usb.core.USBError as e:
            raise USBTransferError(f"Falha em bulk_write: {e}")

    def bulk_read(self, size: int = 512, timeout_ms: int = DEFAULT_TIMEOUT_MS) -> bytes:
        """Le dados do endpoint BULK/INTERRUPT IN"""
        if not (self.dev and self.endpoints and (self.endpoints.bulk_in or self.endpoints.intr_in)):
            raise USBTransferError("Endpoint de leitura (BULK/INTR IN) nao disponivel.")
        ep = self.endpoints.bulk_in or self.endpoints.intr_in
        try:
            data = self.dev.read(ep, size, timeout=timeout_ms)
            LOGGER.debug("bulk_read %d bytes", len(data))
            return bytes(data)
        except usb.core.USBError as e:
            if e.errno is None and "timed out" in str(e).lower():
                # Timeout eh esperado em repouso
                return b""
            raise USBTransferError(f"Falha em bulk_read: {e}")

    def close(self):
        """Fecha e libera recursos do dispositivo"""
        if self.dev:
            for intf in self.claimed_interfaces:
                try:
                    usb.util.release_interface(self.dev, intf)
                except Exception:
                    pass
            try:
                usb.util.dispose_resources(self.dev)
            except Exception:
                pass
            self.dev = None
            self.cfg = None
            self.claimed_interfaces = []
            self.endpoints = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()