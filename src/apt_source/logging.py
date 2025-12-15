import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from functools import wraps


def setup_logging(log_path: Path):
    log_path.parent.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    file_handler = TimedRotatingFileHandler(
        log_path, when="midnight", backupCount=7, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    root.addHandler(file_handler)


def loggable(func):
    root = logging.getLogger()

    @wraps(func)
    def wrapper(*args, **kwargs):
        if root.hasHandlers():
            root.info(f"Call {func.__name__}(args={args}, kwargs={kwargs})")
        try:
            result = func(*args, **kwargs)
            if root.hasHandlers():
                root.info(
                    f"Result {func.__name__} -> {result.__dict__ if hasattr(result, '__dict__') else result}"
                )
            return result
        except Exception as e:
            if root.hasHandlers():
                root.exception(f"Exception {func.__name__} -> {e}")
            raise

    return wrapper
