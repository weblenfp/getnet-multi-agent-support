"""Process-wide logging configuration for sanitized application traces."""
import logging
import sys


TRACE_LOGGER = "getnet.trace"


def configure_trace_logger() -> logging.Logger:
    """Make trace records visible in container stdout exactly once."""
    logger = logging.getLogger(TRACE_LOGGER)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not any(getattr(handler, "_getnet_trace_stdout", False)
               for handler in logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler._getnet_trace_stdout = True
        handler.setLevel(logging.INFO)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    return logger
