import yaml
import os
from pathlib import Path

_CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"
_config: dict = {}


def load_config() -> dict:
    global _config
    with open(_CONFIG_PATH, "r") as f:
        _config = yaml.safe_load(f)
    return _config


def get_config() -> dict:
    if not _config:
        load_config()
    return _config


def get_search_config() -> dict:
    return get_config().get("search", {})


def get_browser_config() -> dict:
    return get_config().get("browser", {"headless": True, "delay_min": 2, "delay_max": 6})


def get_scheduler_config() -> dict:
    return get_config().get("scheduler", {"interval_hours": 4, "run_on_start": True})


def get_app_config() -> dict:
    return get_config().get("app", {"host": "127.0.0.1", "port": 8000, "db_path": "data/jobs.db", "max_daily_applications": 10, "api_key": ""})
