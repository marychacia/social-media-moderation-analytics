from datetime import datetime
from pathlib import Path

LOG_PATH = Path(__file__).parent / "data" / "audit.log"


def log(event: str, detail: str = "") -> str:
    """Append an event to the audit log and return the formatted line."""
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {event}" + (f" | {detail}" if detail else "")
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    return line


def read_all() -> str:
    if not LOG_PATH.exists():
        return ""
    return LOG_PATH.read_text(encoding="utf-8")


def clear() -> None:
    if LOG_PATH.exists():
        LOG_PATH.unlink()
