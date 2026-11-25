import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
def resource_path(relative_path):
    return PROJECT_ROOT / relative_path

def user_data_dir():
    if getattr(sys, "frozen", False):
        base = Path(
            os.getenv("LOCALAPPDATA") or Path.home()
        )
        return base / "PostureAI" / "data"

    return PROJECT_ROOT / "data"