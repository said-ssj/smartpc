"""Basic structured logging setup for SmartPC backend."""

import logging
import sys


def configure_logging(level: str = "INFO") -> None:
    """Configure application-wide root logger."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
        force=True,
    )
