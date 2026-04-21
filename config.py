from pathlib import Path
import os

try:
      from dotenv import load_dotenv
except ImportError:
      def load_dotenv(*args, **kwargs):
          return False

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / ".env")

KANBAN_URL = os.getenv("KANBAN_URL", "http://139.224.244.183:8000").rstrip("/")
KANBAN_PASSWORD = os.getenv("KANBAN_PASSWORD", "").strip()
KANBAN_LOGIN_PATH = os.getenv("KANBAN_LOGIN_PATH", "/login").strip()
KANBAN_COLLECTORS_PATH = os.getenv("KANBAN_COLLECTORS_PATH", "/api/collectors").strip()
KANBAN_BATCH_STATUS_PATH = os.getenv("KANBAN_BATCH_STATUS_PATH", "/api/batch-status").strip()

FEISHU_WEBHOOK = os.getenv("FEISHU_WEBHOOK", "").strip()

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").strip()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "hermes3").strip()

HTTP_TIMEOUT = int(os.getenv("HTTP_TIMEOUT", "180"))
TOP_VENDOR_COUNT = int(os.getenv("TOP_VENDOR_COUNT", "5"))
HTTP_RETRIES = int(os.getenv("HTTP_RETRIES", "2"))
RETRY_SLEEP = float(os.getenv("RETRY_SLEEP", "2"))
USER_AGENT = os.getenv("USER_AGENT", "lw-daily-agent/1.0")