import logging

from app.observability import configure_trace_logger


def test_trace_logger_emits_info_without_propagating():
    logger = configure_trace_logger()
    records = []
    handler = logging.Handler()
    handler.emit = records.append
    logger.addHandler(handler)
    try:
        logger.info('{"event":"test"}')
    finally:
        logger.removeHandler(handler)
    assert records and records[0].getMessage() == '{"event":"test"}'
    assert logger.level == logging.INFO
    assert logger.propagate is False
