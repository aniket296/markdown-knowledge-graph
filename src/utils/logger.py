"""Rotating file logger and thread-safe GUI status queue handler."""

from __future__ import annotations

import logging
import queue
from logging.handlers import RotatingFileHandler

from src.utils.config import get_log_file_path, get_log_level

LOGGER_NAME = "markdown_knowledge_graph"
_STATUS_QUEUE: queue.Queue[str] = queue.Queue(maxsize=200)


class GuiQueueHandler(logging.Handler):
    """Thread-safe logging handler that pushes formatted messages into a queue for the GUI."""

    def __init__(self, target_queue: queue.Queue[str]) -> None:
        super().__init__()
        self._queue = target_queue

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            if self._queue.full():
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    pass
            self._queue.put_nowait(msg)
        except Exception:
            self.handleError(record)


def get_status_queue() -> queue.Queue[str]:
    """Return the shared thread-safe queue for GUI status bar updates."""
    return _STATUS_QUEUE


def setup_logger(name: str = LOGGER_NAME) -> logging.Logger:
    """Configure and return the application rotating file + GUI queue logger."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    level_name = get_log_level()
    level = getattr(logging, level_name, logging.INFO)
    logger.setLevel(level)
    logger.propagate = False

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        log_path = get_log_file_path()
        file_handler = RotatingFileHandler(
            filename=str(log_path),
            maxBytes=2 * 1024 * 1024,  # 2 MB
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        # Fallback cleanly if home directory is not writable
        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(level)
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

    gui_handler = GuiQueueHandler(_STATUS_QUEUE)
    gui_handler.setLevel(logging.INFO)
    gui_handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(gui_handler)

    return logger


def get_logger(module_name: str | None = None) -> logging.Logger:
    """Return the root application logger or a child logger for a specific module."""
    root_logger = setup_logger()
    if not module_name:
        return root_logger
    return root_logger.getChild(module_name)
