import os
import sys
from pathlib import Path

# isolated test DB, no auto-seed race
TEST_DB = Path(__file__).parent / "test_vietlott.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
