from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker


def test_init_database_does_not_seed_in_production(monkeypatch, tmp_path):
    from backend.app.database import init_db
    from backend.app.models.entities import FoodItem, User
    from backend.app.database.session import Base

    db_file = tmp_path / "prod_empty.db"
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    ProdSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)

    monkeypatch.setattr(init_db, "SessionLocal", ProdSession)
    monkeypatch.setattr(init_db.settings, "APP_ENV", "production")
    monkeypatch.setattr(init_db.settings, "DEMO_MODE", False)

    init_db.init_database(seed_if_empty=True)

    s = ProdSession()
    try:
        assert s.query(User).count() == 0
        assert s.query(FoodItem).count() == 0
    finally:
        s.close()


def test_alembic_only_no_runtime_create_all_or_alter():
    init_src = (Path(__file__).resolve().parents[1] / "app" / "database" / "init_db.py").read_text(encoding="utf-8")
    assert "Base.metadata.create_all" not in init_src
    assert "ALTER TABLE" not in init_src


def test_concurrent_async_training_rejected_via_db_lock(client: TestClient, manager_headers: dict):
    from backend.app.database.session import get_db
    from backend.app.main import app
    from backend.app.models.entities import TrainingJob

    override = app.dependency_overrides[get_db]
    db = next(override())
    try:
        db.add(TrainingJob(id="active-lock-job", censoring_strategy="em_censored_imputation", status="running"))
        db.commit()
    finally:
        db.close()

    res = client.post("/api/v1/ml/train/async", headers=manager_headers, json={"censoring_strategy": "em_censored_imputation"})
    assert res.status_code == 409

    db = next(override())
    try:
        job = db.query(TrainingJob).filter(TrainingJob.id == "active-lock-job").first()
        if job:
            db.delete(job)
            db.commit()
    finally:
        db.close()


def test_docker_compose_does_not_expose_postgres_port():
    dc = (Path(__file__).resolve().parents[2] / "docker-compose.yml").read_text(encoding="utf-8")
    assert "5432:5432" not in dc


def test_ci_has_no_pip_audit_ignore_fail_and_has_requirements_dev():
    root = Path(__file__).resolve().parents[2]
    ci = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "|| true" not in ci
    assert "GHSA-placeholder" not in ci
    req_dev = root / "requirements-dev.txt"
    assert req_dev.exists()
    assert "hypothesis" in req_dev.read_text(encoding="utf-8").lower()


def test_backup_and_restore_roundtrip(tmp_path):
    from scripts.backup_restore import backup_sqlite, restore_sqlite

    src_db = tmp_path / "src.db"
    bak_file = tmp_path / "backup.db"
    dst_db = tmp_path / "restored.db"

    eng = create_engine(f"sqlite:///{src_db.as_posix()}")
    with eng.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
        conn.exec_driver_sql("INSERT INTO items (name) VALUES ('Masala Dosa'), ('Idli')")
    eng.dispose()

    backup_sqlite(src_db, bak_file)
    restore_sqlite(bak_file, dst_db)

    eng2 = create_engine(f"sqlite:///{dst_db.as_posix()}")
    insp = inspect(eng2)
    assert "items" in insp.get_table_names()
    with eng2.connect() as conn:
        rows = conn.exec_driver_sql("SELECT name FROM items ORDER BY id").fetchall()
    eng2.dispose()
    assert [r[0] for r in rows] == ["Masala Dosa", "Idli"]


def test_render_postgres_url_and_cors_normalization():
    from backend.app.core.config import Settings

    s = Settings(
        DATABASE_URL="postgres://user:pass@host:5432/db",
        RENDER_EXTERNAL_URL="https://smart-canteen-planner.onrender.com",
    )
    assert s.normalized_database_url == "postgresql+psycopg://user:pass@host:5432/db"
    assert "https://smart-canteen-planner.onrender.com" in s.cors_origins_list

    s2 = Settings(DATABASE_URL="postgresql://user:pass@host:5432/db")
    assert s2.normalized_database_url == "postgresql+psycopg://user:pass@host:5432/db"
