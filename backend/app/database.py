from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy import text

from app.config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_sqlite_schema() -> None:
    if not settings.database_url.startswith("sqlite"):
        return
    with engine.begin() as connection:
        object_columns = connection.execute(text("PRAGMA table_info(level_objects)")).fetchall()
        object_column_names = {row[1] for row in object_columns}
        if object_columns and "mask_url" not in object_column_names:
            connection.execute(text("ALTER TABLE level_objects ADD COLUMN mask_url TEXT"))

        level_columns = connection.execute(text("PRAGMA table_info(levels)")).fetchall()
        level_column_names = {row[1] for row in level_columns}
        migrations = {
            "processing_stage": "ALTER TABLE levels ADD COLUMN processing_stage VARCHAR(40) DEFAULT 'queued'",
            "processing_progress": "ALTER TABLE levels ADD COLUMN processing_progress INTEGER DEFAULT 0",
            "processing_message": "ALTER TABLE levels ADD COLUMN processing_message TEXT DEFAULT ''",
            "processing_done": "ALTER TABLE levels ADD COLUMN processing_done INTEGER DEFAULT 0",
            "processing_total": "ALTER TABLE levels ADD COLUMN processing_total INTEGER DEFAULT 0",
            "requested_segments": "ALTER TABLE levels ADD COLUMN requested_segments INTEGER DEFAULT 10",
            "process_all_segments": "ALTER TABLE levels ADD COLUMN process_all_segments BOOLEAN DEFAULT 0",
            "processing_stop_requested": "ALTER TABLE levels ADD COLUMN processing_stop_requested BOOLEAN DEFAULT 0",
            "processing_keep_partial": "ALTER TABLE levels ADD COLUMN processing_keep_partial BOOLEAN DEFAULT 1",
        }
        for column_name, statement in migrations.items():
            if level_columns and column_name not in level_column_names:
                connection.execute(text(statement))
