from pathlib import Path
import os

from dotenv import load_dotenv


load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
AUDIT_LOG_PATH = DATA_DIR / "audit_log.jsonl"
FEEDBACK_PATH = DATA_DIR / "officer_feedback.json"

MIFOS_BASE_URL = os.getenv(
    "MIFOS_BASE_URL",
    "https://demo.mifos.io/fineract-provider/api/v1",
)
MIFOS_TENANT_ID = os.getenv("MIFOS_TENANT_ID", "default")
MIFOS_USERNAME = os.getenv("MIFOS_USERNAME", "")
MIFOS_PASSWORD = os.getenv("MIFOS_PASSWORD", "")

DEFAULT_AUTONOMY_LEVEL = os.getenv("AUTONOMY_LEVEL", "medium").lower()
