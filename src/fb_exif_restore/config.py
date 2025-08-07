import logging
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    force_replace: bool = False
    include_videos: bool = False
    path: Path | None = None


C = Config()


def configure_logging(level: int = logging.INFO) -> None:
    """
    Configure basic stdout logging for all loggers under fb_exif_restore.
    """
    logger = logging.getLogger("fb_exif_restore")

    # Remove any existing handlers to avoid duplicates
    for handler in logger.handlers:
        logger.removeHandler(handler)

    # Create stdout handler
    handler = logging.StreamHandler(sys.stdout)

    # Create formatter
    formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    handler.setFormatter(formatter)

    # Add handler to logger
    logger.addHandler(handler)
    logger.setLevel(level)

    # Prevent propagation to avoid duplicate messages
    logger.propagate = False
