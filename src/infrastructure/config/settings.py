"""Run-time configuration, built once and passed to the composition root."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    csv_path: Path = Path("data/Supermarket_dataset_PAI.csv")
    db_path: Path = Path("data/basket.db")
    output_dir: Path = Path("output")
    log_path: Path = Path("logs/activity.log")
    log_max_bytes: int = 1_000_000
    log_backup_count: int = 7
    duplicate_policy: str = "quantity"  # "quantity" | "drop"
    min_support: float = 0.001  # for association rules
