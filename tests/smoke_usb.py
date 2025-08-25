# Teste simples de import e descoberta
import pytest
from src.inline6_usb import Inline6USB

def test_discover():
    """Teste basico de descoberta - deve funcionar mesmo sem hardware"""
    devs = Inline6USB.discover()
    assert isinstance(devs, list)
    # Nao falha mesmo sem hardware