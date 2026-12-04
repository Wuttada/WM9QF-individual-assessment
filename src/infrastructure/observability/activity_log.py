"""ActivityLogger: one place that decides how user/system actions are recorded."""

import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any


def _jsonable(value: object) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(v) for v in value]
    return str(value)


class ActivityLogger:
    def __init__(
        self,
        log_file: Path | None = None,
        max_bytes: int = 1_000_000,
        backup_count: int = 7,
    ) -> None:
        # Unique name per instance so handlers are never shared or duplicated
        self._logger = logging.getLogger(f"basket.activity.{id(self)}")
        self._logger.setLevel(logging.INFO)
        self._logger.propagate = False
        if log_file is not None:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            handler = RotatingFileHandler(
                log_file,
                maxBytes=max_bytes,
                backupCount=backup_count,
                encoding="utf-8",
            )
            self._logger.addHandler(handler)

    def info(self, action: str, **details: object) -> None:
        self._logger.info(self._format_record("INFO", action, details))

    def error(self, action: str, **details: object) -> None:
        self._logger.error(self._format_record("ERROR", action, details))

    @staticmethod
    def _format_record(level: str, action: str, details: dict[str, object]) -> str:
        payload = {
            "level": level,
            "event": action,
            "details": _jsonable(details),
        }
        return json.dumps(payload, ensure_ascii=False)
