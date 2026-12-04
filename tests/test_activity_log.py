import json

from infrastructure.observability.activity_log import ActivityLogger


def test_activity_logger_writes_structured_json(tmp_path):
    log_path = tmp_path / "activity.log"
    logger = ActivityLogger(log_path)

    logger.info("ingest", rows_in=10, rows_kept=8, tags=["daily", "manual"])

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry == {
        "level": "INFO",
        "event": "ingest",
        "details": {
            "rows_in": 10,
            "rows_kept": 8,
            "tags": ["daily", "manual"],
        },
    }


def test_activity_logger_stringifies_non_json_types(tmp_path):
    log_path = tmp_path / "activity.log"
    logger = ActivityLogger(log_path)

    logger.error("search", criteria={"start": object()})

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["level"] == "ERROR"
    assert entry["event"] == "search"
    assert isinstance(entry["details"]["criteria"]["start"], str)


def test_activity_logger_rotates_files(tmp_path):
    log_path = tmp_path / "activity.log"
    logger = ActivityLogger(log_path, max_bytes=250, backup_count=2)

    for index in range(25):
        logger.info("event", idx=index, payload="x" * 40)

    assert log_path.exists()
    rotated = tmp_path / "activity.log.1"
    assert rotated.exists()
