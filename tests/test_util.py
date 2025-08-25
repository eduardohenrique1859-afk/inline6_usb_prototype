"""Testes para módulo util.py"""
import pytest
import logging
import os
from src.util import get_logger


class TestLogger:
    """Testa funcionalidade do logger"""
    
    def test_get_logger_default(self):
        """Teste do logger com configuração padrão"""
        # Limpar variável de ambiente se existir
        if 'INLINE6_LOG' in os.environ:
            del os.environ['INLINE6_LOG']
        
        logger = get_logger("test")
        assert logger.name == "inline6.test"
        assert logger.level == logging.INFO
        assert len(logger.handlers) > 0
    
    def test_get_logger_debug_mode(self):
        """Teste do logger em modo DEBUG"""
        os.environ['INLINE6_LOG'] = '1'
        
        logger = get_logger("test_debug")
        assert logger.name == "inline6.test_debug"
        assert logger.level == logging.DEBUG
        
        # Limpar variável
        del os.environ['INLINE6_LOG']
    
    def test_get_logger_singleton_behavior(self):
        """Verifica que o mesmo logger não cria handlers duplicados"""
        logger1 = get_logger("same_name")
        handler_count_1 = len(logger1.handlers)
        
        logger2 = get_logger("same_name")
        handler_count_2 = len(logger2.handlers)
        
        assert logger1 is logger2
        assert handler_count_1 == handler_count_2
    
    def test_logger_custom_name(self):
        """Teste do logger com nome customizado"""
        logger = get_logger("custom_test")
        assert logger.name == "inline6.custom_test"
    
    def test_logger_default_name(self):
        """Teste do logger com nome padrão"""
        logger = get_logger()
        assert logger.name == "inline6"