import os
import importlib
import pytest


@pytest.fixture(scope="session", autouse=True)
def _force_sqlite_for_tests(tmp_path_factory):
    # force sqlite for tests unless DATABASE_URL is explicitly set
    if not os.getenv("DATABASE_URL"):
        db_file = tmp_path_factory.mktemp("db") / "test.sqlite"
        os.environ["DATABASE_URL"] = f"sqlite+pysqlite:///{db_file}"

    # reload modules so db.py uses sqlite engine
    import cli_orange.infra.config as config
    import db as db_module

    importlib.reload(config)
    importlib.reload(db_module)

    yield


@pytest.fixture(autouse=True)
def db_reset():
    """
    Drop + recreate tables before each test so tables ALWAYS exist.
    """
    import db as db_module
    from cli_orange.data.models import Base

    Base.metadata.drop_all(bind=db_module.engine)
    Base.metadata.create_all(bind=db_module.engine)
    yield
