# cli_orange/infra/config.py
import os

# A2: Database URL config. For local MySQL you’ll override this via env var.
DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    # default is a placeholder; you will set a real one later, e.g.
    # mysql+pymysql://user:password@localhost:3306/orange_cli
    "mysql+pymysql://user:password@localhost:3306/orange_cli",
)
