from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session

from contextlib import contextmanager
# импортируем Base, который используется в моделях
from infrastructure.adapters.db.models.models import Base

class Database:
    def __init__(self, session_factory):
        self._session_factory = session_factory

    @classmethod
    def create_session_factory(cls, db_url: str):
        engine = create_engine(db_url, echo=False, future=True)
        Base.metadata.create_all(engine)
        return cls(sessionmaker(bind=engine))
    
    #def get_session(self):
    #    return self.session
    
    @contextmanager
    def get_session(self):
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()