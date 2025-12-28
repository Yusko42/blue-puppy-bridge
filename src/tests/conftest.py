import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from infrastructure.adapters.db.models.models import Base
from infrastructure.adapters.db.processedpostrepo import ProcessedPostRepository
from application.statussyncservice import StatusSyncService

from infrastructure.adapters.db.database import Database

@pytest.fixture
def session_factory():
    db = Database.create_session_factory("sqlite:///:memory:")
    return db.get_session()


@pytest.fixture
def processed_post_repo(session_factory):
    return ProcessedPostRepository(session_factory)


@pytest.fixture
def status_sync_service(processed_post_repo):
    return StatusSyncService(processed_post_repo)
