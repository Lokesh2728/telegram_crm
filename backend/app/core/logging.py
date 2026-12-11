"""Centralized logging configuration with sensitive data sanitization."""

import logging
import re
import sys
from typing import Any
from app.core.config import get_settings


class SensitiveDataFilter(logging.Filter):
    """Filter that masks sensitive tokens such as passwords, hashes, and OTP codes."""

    # Matches patterns like phone_code=12345 or code: '123456' or password=xxx
    SENSITIVE_PATTERNS = [
        (re.compile(r"(password['\"]?\s*[:=]\s*['\"])([^'\"]+)(['\"])", re.IGNORECASE), r"\1******\3"),
        (re.compile(r"(code['\"]?\s*[:=]\s*['\"]?)(\d{4,8})(['\"]?)", re.IGNORECASE), r"\1******\3"),
        (re.compile(r"(api_hash['\"]?\s*[:=]\s*['\"])([^'\"]+)(['\"])", re.IGNORECASE), r"\1******\3"),
        (re.compile(r"(phone_code_hash['\"]?\s*[:=]\s*['\"])([^'\"]+)(['\"])", re.IGNORECASE), r"\1******\3"),
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            for pattern, repl in self.SENSITIVE_PATTERNS:
                record.msg = pattern.sub(repl, record.msg)
        return True


def setup_logging() -> None:
    """Configure structured logging for the application."""
    settings = get_settings()
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s (%(filename)s:%(lineno)d): %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    handler.addFilter(SensitiveDataFilter())

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # Avoid duplicate handlers if setup_logging is called multiple times
    if not any(isinstance(h, logging.StreamHandler) for h in root_logger.handlers):
        root_logger.addHandler(handler)
    else:
        root_logger.handlers = [handler]

    # Silence noisy third-party loggers
    logging.getLogger("telethon").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("asyncmy").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Convenience function to get a logger with module name."""
    return logging.getLogger(name)

