import os

# Test-only secret. Production runs must provide their own SECRET_KEY.
os.environ.setdefault(
    "SECRET_KEY",
    "inventoryx-test-only-secret-key-never-use-in-production-48",
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.session import Base, get_db
from app.models.user import User
from app.main import app


@pytest.fixture
def client():
    test_database_url = os.getenv("TEST_DATABASE_URL")
    if test_database_url:
        # CI uses PostgreSQL so integration tests exercise the production dialect.
        engine = create_engine(test_database_url, pool_pre_ping=True)
    else:
        # Fast, isolated in-memory database for local development.
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    app.state.testing_session_factory = testing_session
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def auth_headers(client):
    response = client.post(
        "/auth/register",
        json={
            "email": "owner@example.com",
            "full_name": "Inventory Owner",
            "password": "strong-password",
        },
    )
    assert response.status_code == 201
    with app.state.testing_session_factory() as db:
        user = db.get(User, response.json()["id"])
        user.role = "staff"
        db.commit()

    login = client.post(
        "/auth/login",
        data={"username": "owner@example.com", "password": "strong-password"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.fixture
def customer_headers(client):
    response = client.post(
        "/auth/register",
        json={
            "email": "customer@example.com",
            "full_name": "Inventory Customer",
            "password": "strong-password",
        },
    )
    assert response.status_code == 201
    login = client.post(
        "/auth/login",
        data={"username": "customer@example.com", "password": "strong-password"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.fixture
def admin_headers(client):
    response = client.post(
        "/auth/register",
        json={
            "email": "admin@example.com",
            "full_name": "Inventory Admin",
            "password": "strong-password",
        },
    )
    assert response.status_code == 201
    with app.state.testing_session_factory() as db:
        user = db.get(User, response.json()["id"])
        user.role = "admin"
        db.commit()
    login = client.post(
        "/auth/login",
        data={"username": "admin@example.com", "password": "strong-password"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}
