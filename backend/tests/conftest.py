import sys
import os
import pytest
os.environ.setdefault("AUTH_SECRET", "test-secret-that-is-long-enough-for-auth")

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker
from app.core.rate_limit import reset_rate_limits
from app.database import Base, get_db
from app.main import app

# In-memory SQLite engine for tests with StaticPool
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="function")
def db_session():
    reset_rate_limits()
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        registered = test_client.post("/api/auth/register", json={"email": "test@example.invalid", "password": "Strong test password 123!"})
        assert registered.status_code == 201, registered.text
        test_client.headers["Authorization"] = "Bearer " + registered.json()["access_token"]
        yield test_client
    app.dependency_overrides.clear()
