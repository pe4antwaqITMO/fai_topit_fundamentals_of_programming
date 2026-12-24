from __future__ import annotations

import functools
import logging
from pathlib import Path
from typing import Any, Callable, TypeVar

F = TypeVar("F", bound=Callable[..., Any])


def configure_logging(log_path: Path = Path("data/course_tracker.log")) -> logging.Logger:
    logger = logging.getLogger("course_tracker")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    return logger


def log_operation(func: F) -> F:
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        logger = logging.getLogger("course_tracker")
        logger.info("Вызов %s", func.__name__)
        try:
            result = func(*args, **kwargs)
        except Exception as exc:
            logger.warning("Ошибка в %s: %s", func.__name__, exc)
            raise
        logger.info("Успешно завершено %s", func.__name__)
        return result

    return wrapper  # type: ignore[return-value]
