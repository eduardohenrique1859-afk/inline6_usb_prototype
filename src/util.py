import logging
import os

def get_logger(name: str = "inline6"):
    """
    Cria e configura um logger com nivel baseado na variavel de ambiente INLINE6_LOG.
    """
    level = logging.DEBUG if os.getenv("INLINE6_LOG") else logging.INFO
    # Adiciona prefixo "inline6." se não estiver presente
    full_name = name if name == "inline6" or name.startswith("inline6.") else f"inline6.{name}"
    logger = logging.getLogger(full_name)
    if not logger.handlers:
        logger.setLevel(level)
        ch = logging.StreamHandler()
        ch.setLevel(level)
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        ch.setFormatter(fmt)
        logger.addHandler(ch)
    return logger