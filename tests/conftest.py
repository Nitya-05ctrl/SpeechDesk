import os, sys, tempfile
from pathlib import Path

# Configure before the app is imported: mock speech engine and a throwaway SQLite database.
os.environ["ENGINE"] = "mock"
os.environ["DATABASE_URL"] = "sqlite:///" + str(Path(tempfile.mkdtemp()) / "test.db")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c
