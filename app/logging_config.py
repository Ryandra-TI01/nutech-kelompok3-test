import logging
import sys
import time


class UTCFormatter(logging.Formatter):
    """Formatter outputting timestamps in UTC ISO-8601 for Logstash Grok parsing."""

    converter = time.gmtime


def setup_logging(level: str = "INFO") -> logging.Logger:
    """Configure root stdout logger with a consistent, Grok-friendly format."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        UTCFormatter(
            fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%SZ",
        )
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()
    root_logger.addHandler(handler)

    return logging.getLogger("nutech.app")
