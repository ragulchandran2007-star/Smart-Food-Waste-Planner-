import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import get_settings
from backend.app.core.security import hash_password
from backend.app.database.init_db import seed_items_and_records
from backend.app.database.session import Base, get_db
from backend.app.main import app
from backend.app.models.entities import CostAssumption, Organization, User


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("db") / "test_canteen.db"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    settings = get_settings()
    org = Organization(id=1, name="Default Campus Canteen", slug="default-canteen")
    db.add(org)
    db.flush()
    db.add(
        User(
            username=settings.DEMO_MANAGER_USER,
            password_hash=hash_password(settings.DEMO_MANAGER_PASSWORD),
            role="manager",
            email_verified=True,
            is_active=True,
        )
    )
    db.add(
        User(
            username=settings.DEMO_VIEWER_USER,
            password_hash=hash_password(settings.DEMO_VIEWER_PASSWORD),
            role="viewer",
            email_verified=True,
            is_active=True,
        )
    )
    db.add(
        CostAssumption(
            name="Test Policy",
            shortage_penalty_per_unit=25.0,
            waste_disposal_cost_per_unit=3.0,
            conservative_service_level=0.50,
            balanced_service_level=0.72,
            high_demand_service_level=0.90,
            time_horizon_days=30,
            is_active=True,
        )
    )
    db.commit()
    seed_items_and_records(db)
    db.close()

    def override_get_db():
        s = TestingSessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def manager_headers(client: TestClient) -> dict:
    settings = get_settings()
    res = client.post(
        "/api/v1/auth/login",
        json={"username": settings.DEMO_MANAGER_USER, "password": settings.DEMO_MANAGER_PASSWORD},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture(scope="module")
def viewer_headers(client: TestClient) -> dict:
    settings = get_settings()
    res = client.post(
        "/api/v1/auth/login",
        json={"username": settings.DEMO_VIEWER_USER, "password": settings.DEMO_VIEWER_PASSWORD},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}
