import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
DATA_DIR = ROOT / "data"
SESSION_PATH = DATA_DIR / "account"


def load_config(path: Path = CONFIG_PATH) -> dict:
    if not path.exists():
        return {"api_id": "", "api_hash": ""}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {
        "api_id": str(raw.get("api_id", "")).strip(),
        "api_hash": str(raw.get("api_hash", "")).strip(),
    }


def save_config(api_id: str, api_hash: str, path: Path = CONFIG_PATH) -> None:
    payload = {"api_id": api_id.strip(), "api_hash": api_hash.strip()}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    path.chmod(0o600)


def parse_api_id(value: str) -> int:
    text = value.strip()
    if not text.isdigit():
        raise ValueError("api_id — это число со страницы my.telegram.org.")
    return int(text)
