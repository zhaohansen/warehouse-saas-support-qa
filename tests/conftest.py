"""Run offline tests with the tracked example, independent of local credentials."""
import os
from pathlib import Path

os.environ.setdefault("QA_CONFIG_PATH", str(Path(__file__).resolve().parents[1] / "base/config.example.ini"))
