import argparse
import binascii
import sys
from .inline6_usb import Inline6USB, USBOpenError, USBTransferError

def _hex_to_bytes(hex_str: str) -> bytes:
    """Converte string hexadecimal para bytes"""
    s = hex_str.replace(" ", "").replace("\n", "").replace("\t", "")
    return binascii.unhexlify(s)

def cmd_list(args):
    """Lista dispositivos INLINE6 conectados"""
    devs = Inline6USB.discover()
    if not devs:
        print("Nenhum INLINE6 encontrado.")
        return 1
    for i, d in enumerate(devs):
        print(f"[{i}] bus={d.get('bus')} addr={d.get('address')} "
              f"VID=0x{d['idVendor']:04X} PID=0x{d['idProduct']:04X} "
              f"manufacturer={d.get('manufacturer')} product={d.get('product')} serial={d.get('serial')}")
    return 0

def cmd_info(args):
    """Exibe informacoes detalhadas do dispositivo"""
    try:
        dev = Inline6USB()
        dev.open(index=args.index)
        info = dev.get_info()
        print("Dispositivo:")
        for k, v in info.items():
            print(f"  {k}: {v}")
        dev.close()
        return 0
    except USBOpenError as e:
        print(f"Erro: {e}")
        return 2

def cmd_read(args):
    """Le dados do endpoint IN (bulk/interrupt)"""
    try:
        dev = Inline6USB()
        dev.open(index=args.index)
        data = dev.bulk_read(size=args.size, timeout_ms=args.timeout)
        if data:
            print(f"Recebidos {len(data)} bytes: {data.hex(' ')}")
        else:
            print("Sem dados (timeout).")
        dev.close()
        return 0
    except (USBOpenError, USBTransferError) as e:
        print(f"Erro: {e}")
        return 3

def cmd_loop_read(args):
    """Le dados continuamente do endpoint IN"""
    try:
        dev = Inline6USB()
        dev.open(index=args.index)
        print("Lendo continuamente... Ctrl+C para sair.")
        while True:
            data = dev.bulk_read(size=args.size, timeout_ms=args.timeout)
            if data:
                print(f"{len(data)} bytes: {data.hex(' ')}")
    except KeyboardInterrupt:
        print("\nEncerrado pelo usuario.")
        return 0
    except (USBOpenError, USBTransferError) as e:
        print(f"Erro: {e}")
        return 4
    finally:
        try:
            dev.close()
        except Exception:
            pass

def cmd_write(args):
    """Envia dados (hex) para o endpoint BULK OUT"""
    try:
        payload = _hex_to_bytes(args.hex)
    except Exception as e:
        print(f"HEX invalido: {e}")
        return 5
    try:
        dev = Inline6USB()
        dev.open(index=args.index)
        n = dev.bulk_write(payload, timeout_ms=args.timeout)
        print(f"Enviados {n} bytes.")
        dev.close()
        return 0
    except (USBOpenError, USBTransferError) as e:
        print(f"Erro: {e}")
        return 6

def main():
    """Funcao principal do CLI"""
    p = argparse.ArgumentParser(prog="inline6-usb-cli", 
                                description="CLI de validacao USB para Cummins INLINE6 (pyusb)")
    sub = p.add_subparsers(dest="cmd", required=True)

    # Comando list
    sp = sub.add_parser("list", help="Listar dispositivos INLINE6 conectados")
    sp.set_defaults(func=cmd_list)

    # Comando info
    sp = sub.add_parser("info", help="Exibir informacoes detalhadas do dispositivo")
    sp.add_argument("--index", type=int, default=0, help="Indice do dispositivo na lista (padrao: 0)")
    sp.set_defaults(func=cmd_info)

    # Comando read
    sp = sub.add_parser("read", help="Ler dados do endpoint IN (bulk/interrupt)")
    sp.add_argument("--index", type=int, default=0)
    sp.add_argument("--size", type=int, default=512)
    sp.add_argument("--timeout", type=int, default=200)
    sp.set_defaults(func=cmd_read)

    # Comando loop-read
    sp = sub.add_parser("loop-read", help="Ler continuamente do endpoint IN")
    sp.add_argument("--index", type=int, default=0)
    sp.add_argument("--size", type=int, default=64)
    sp.add_argument("--timeout", type=int, default=100)
    sp.set_defaults(func=cmd_loop_read)

    # Comando write
    sp = sub.add_parser("write", help="Enviar dados (hex) para o endpoint BULK OUT [use com cautela]")
    sp.add_argument("--index", type=int, default=0)
    sp.add_argument("--hex", type=str, required=True)
    sp.add_argument("--timeout", type=int, default=200)
    sp.set_defaults(func=cmd_write)

    args = p.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()