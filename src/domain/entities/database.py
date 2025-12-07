from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session, declarative_base

class Database:
    def __init__(self):
        self._Base = declarative_base()

    def create_session_factory(self, db_url: str):
        engine = create_engine(db_url, echo=True)
        self._Base.metadata.create_all(engine)
        return scoped_session(sessionmaker(bind=engine))