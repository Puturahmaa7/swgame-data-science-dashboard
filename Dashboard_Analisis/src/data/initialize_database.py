import os
from dotenv import load_dotenv
from src.data.analysis_config import AppSettings
from src.data import analysis_store, database_connection

PROJECT_ROOT = database_connection.ROOT
load_dotenv(PROJECT_ROOT / ".env")


def main():
    settings = AppSettings()
    source_url = os.getenv("SOURCE_DATABASE_URL")
    analytics_url = (
        os.getenv("ANALYSIS_DATABASE_URL")
        or os.getenv("ANALYTICS_DATABASE_URL")
        or source_url
    )

    def get_database_url(key):
        return {
            "source_url": source_url,
            "analytics_url": analytics_url,
        }.get(key)

    _, analytics_engine = database_connection.engines_from_settings(
        get_database_url,
        settings.schema,
    )

    analysis_store.ensure_schema(
        analytics_engine,
        settings.schema,
    )

    print(f'Skema "{settings.schema}" berhasil disiapkan.')

if __name__ == "__main__":
    main()