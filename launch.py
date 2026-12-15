"""Bootstrap diagnostics survive failures before the Qt application starts."""
import os
from pathlib import Path
import traceback


def start() -> int:
    try:
        from app.main import main
        return main()
    except Exception:
        directory = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "FVTT Map Forge" / "logs"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "bootstrap-error.log").write_text(traceback.format_exc(), encoding="utf-8")
        raise

if __name__ == "__main__":
    raise SystemExit(start())
