from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

engine = create_engine(str(settings.DATABASE_URL), pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    # Each request starts without an organization; the auth dependency (or the
    # public-organization dependency) sets it. See app.core.tenancy.
    from app.core.tenancy import clear_organization

    clear_organization(db)
    try:
        yield db
    finally:
        db.close()
