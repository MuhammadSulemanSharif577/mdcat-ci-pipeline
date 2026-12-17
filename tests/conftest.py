import pytest
from fastapi.testclient import TestClient
from app.main import app, students
@pytest.fixture
def client():
    students.clear()
    with TestClient(app) as c: yield c
    students.clear()
