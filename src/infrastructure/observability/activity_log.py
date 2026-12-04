"""ActivityLogger: one place that decides how user/system actions are recorded."""

import logging
from pathlib import Path


class ActivityLogger:
    def __init__(self, log_file: Path | None = None) -> None:
        # Unique name per instance so handlers are never shared or duplicated
        self._logger = logging.getLogger(f"basket.activity.{id(self)}")
        self._logger.setLevel(logging.INFO)
        self._logger.propagate = False
        if log_file is not None:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            handler = logging.FileHandler(log_file, encoding="utf-8")
            handler.setFormatter(
                logging.Formatter("%(asctime)s %(levelname)s %(message)s")
            )
            self._logger.addHandler(handler)

    def info(self, action: str, **details: object) -> None:
        self._logger.info(self._format(action, details))

    def error(self, action: str, **details: object) -> None:
        self._logger.error(self._format(action, details))

    @staticmethod
    def _format(action: str, details: dict[str, object]) -> str:
        return action + "".join(f" {k}={v!r}" for k, v in details.items())
