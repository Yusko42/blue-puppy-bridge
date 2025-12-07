from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session, declarative_base

Base = declarative_base()

class Database:
    def __init__(self, session):
        self.session = session

    @classmethod
    def create_session_factory(cls, db_url: str):
        engine = create_engine(db_url, echo=True)
        Base.metadata.create_all(engine)
        return cls(scoped_session(sessionmaker(bind=engine)))
    
    def get_session(self):
        return self.session