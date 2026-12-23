from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.database import Base, create_db_engine
from app.main import create_app


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    """Provide a TestClient backed by an isolated in-memory SQLite database."""
    test_settings = Settings(
        app_name="NuTech Digital Test API",
        app_env="testing",
        app_version="1.0.0-test",
        database_url="sqlite:///:memory:",
        log_level="INFO",
    )
    engine = create_db_engine(test_settings.database_url, use_static_pool=True)
    Base.metadata.create_all(bind=engine)
    app = create_app(settings=test_settings, engine=engine)

    with TestClient(app) as test_client:
        yield test_client

    Base.metadata.drop_all(bind=engine)
    engine.dispose()
