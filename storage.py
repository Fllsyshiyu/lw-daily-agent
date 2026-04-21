import json
from datetime import datetime
from pathlib import Path

from config import DATA_DIR

RAW_DIR = DATA_DIR / "raw"
SUMMARY_DIR = DATA_DIR / "summary"
MESSAGE_DIR = DATA_DIR / "message"

for d in [RAW_DIR, SUMMARY_DIR, MESSAGE_DIR]:
      d.mkdir(parents=True, exist_ok=True)


def _ts():
      return datetime.now().strftime("%Y%m%d_%H%M%S")


def save_raw(name, payload):
      path = RAW_DIR / f"{name}_{_ts()}.json"
      path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
      return path


def save_summary(name, payload):
      path = SUMMARY_DIR / f"{name}_{_ts()}.json"
      path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
      return path


def save_message(name, text):
      path = MESSAGE_DIR / f"{name}_{_ts()}.txt"
      path.write_text(text, encoding="utf-8")
      return path