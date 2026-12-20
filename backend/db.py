from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import config


def _sqlalchemy_url(url: str) -> str:
    """Neon gives 'postgresql://...'; tell SQLAlchemy to use the psycopg (v3) driver."""
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


engine = create_engine(_sqlalchemy_url(config.DATABASE_URL), pool_pre_ping=True)
SessionLocal = sessionmaker(engine)

if __name__ == "__main__":
    with engine.connect() as conn:
        print(conn.execute(text("SELECT version()")).scalar_one())