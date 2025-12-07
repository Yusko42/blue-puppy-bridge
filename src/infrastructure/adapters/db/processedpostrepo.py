from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert

from sqlalchemy.orm import Session
from datetime import datetime

from infrastructure.adapters.db.models.models import ProcessedPostDB, ChannelResultDB
from domain.entities.processedpost import ProcessedPost
from domain.entities.enum_source import Status, ChannelResultStatus
from domain.ports.i_processedpostrepo import IProcessedPostRepository

class ProcessedPostRepository(IProcessedPostRepository):
    def __init__(self, session_factory):
        self._session_factory = session_factory

    def create_tables(self):
        from infrastructure.adapters.db.models.models import Base
        with self._session_factory() as s:
            Base.metadata.create_all(s.bind)

    def insert_if_not_exists(self, post_id: str, payload_hash: str | None = None) -> bool:
        """
        Returns True if inserted (we own processing), False if it already existed.
        """
        with self._session_factory() as session:
            now = datetime.now().isoformat()

            stmt = (
                insert(ProcessedPostDB)
                .values(
                    post_id=post_id,
                    started_at=now,
                    finished_at=None,
                    attempts=0,
                    payload_hash=payload_hash,
                    status=Status.PROCESSING.value,
                )
                .on_conflict_do_nothing(index_elements=["post_id"])
            )
            res = session.execute(stmt)
            session.commit()

            return res.rowcount == 1

    def load(self, post_id: str) -> ProcessedPost | None:
        """Load DB → ProcessedPost."""
        with self._session_factory() as session:
            q = session.execute(
                select(ProcessedPostDB)
                .where(ProcessedPostDB.post_id == post_id)
            ).scalar_one_or_none()

            if not q:
                return None

            # Load domain model
            pp = ProcessedPost(q.post_id)
            pp.started_at = q.started_at
            pp.finished_at = q.finished_at
            pp.attempts = q.attempts
            pp.last_error = q.last_error
            pp.status = Status(q.status)

            # channel results
            for cr in q.channel_results:
                chat = cr.chat_id
                if cr.status == ChannelResultStatus.OK.value:
                    pp.results_per_channel[chat] = ChannelResultStatus.OK
                    pp.channel_message_ids[chat] = cr.tg_message_id
                elif cr.status == ChannelResultStatus.FAILED.value:
                    pp.results_per_channel[chat] = ChannelResultStatus.FAILED
                    pp.channel_errors[chat] = cr.error
                else:
                    pp.results_per_channel[chat] = ChannelResultStatus.PENDING


            return pp

    def save(self, pp: ProcessedPost):
        """Save domain ProcessedPost → DB."""
        with self._session_factory() as session:
            # upsert processed_posts
            stmt = (
                insert(ProcessedPostDB)
                .values(
                    post_id=pp.post_id,
                    started_at=pp.started_at,
                    finished_at=pp.finished_at,
                    attempts=pp.attempts,
                    payload_hash=pp.payload_hash,
                    status=pp.status.value,
                    last_error=pp.last_error,
                )
                .on_conflict_do_update(
                    index_elements=["post_id"],
                    set_={
                        "started_at": pp.started_at,
                        "finished_at": pp.finished_at,
                        "attempts": pp.attempts,
                        "payload_hash": pp.payload_hash,
                        "status": pp.status.value,
                        "last_error": pp.last_error,
                    }
                )
            )
            session.execute(stmt)

            # upsert channel_results
            for chat_id, st in pp.results_per_channel.items():
                session.execute(
                    insert(ChannelResultDB)
                    .values(
                        post_id=pp.post_id,
                        chat_id=chat_id,
                        status=st.value,
                        tg_message_id=pp.channel_message_ids.get(chat_id),
                        error=pp.channel_errors.get(chat_id),
                        created_at=datetime.now().isoformat()
                    )
                    .on_conflict_do_update(
                        index_elements=[ChannelResultDB.post_id, ChannelResultDB.chat_id],
                        set_={
                            "status": st.value,
                            "tg_message_id": pp.channel_message_ids.get(chat_id),
                            "error": pp.channel_errors.get(chat_id),
                            "created_at": datetime.now().isoformat(),
                        }
                    )
                )

            session.commit()

    #  Helper for single result 
    def mark_channel_result(
        self, post_id: str, chat_id: str,
        status: ChannelResultStatus,
        msg_id=None, error=None
    ):
        self._update_channel_and_recompute(post_id, chat_id, status, msg_id, error)

    def _update_channel_and_recompute(self, post_id, chat_id, status, msg_id, error):
        with self._session_factory() as session:

            # Upsert channel_results
            session.execute(
                insert(ChannelResultDB)
                .values(
                    post_id=post_id,
                    chat_id=chat_id,
                    status=status.value,
                    tg_message_id=msg_id,
                    error=error,
                    created_at=datetime.now().isoformat()
                )
                .on_conflict_do_update(
                    index_elements=["post_id", "chat_id"],
                    set_={
                        "status": status.value,
                        "tg_message_id": msg_id,
                        "error": error,
                        "created_at": datetime.now().isoformat(),
                    }
                )
            )

            # Recompute aggregated status
            rows = session.execute(
                select(ChannelResultDB.status).where(ChannelResultDB.post_id == post_id)
            ).scalars().all()

            statuses = set(rows)
            if statuses == {ChannelResultStatus.OK.value}:
                agg = Status.SUCCESS.value
            elif statuses == {ChannelResultStatus.FAILED.value}:
                agg = Status.FAILED.value
            elif ChannelResultStatus.PENDING.value in statuses:
                agg = Status.PROCESSING.value
            else:
                agg = Status.PARTIAL.value

            # Update processed_post
            if status == ChannelResultStatus.FAILED:
                session.execute(
                    insert(ProcessedPostDB)
                    .values(
                        post_id=post_id,
                        started_at=datetime.now().isoformat(),
                        attempts=1,
                        status=agg,
                        last_error=error
                    )
                    .on_conflict_do_update(
                        index_elements=["post_id"],
                        set_={
                            "attempts": ProcessedPostDB.attempts + 1,
                            "status": agg,
                            "last_error": error,
                        }
                    )
                )
            else:
                session.execute(
                    insert(ProcessedPostDB)
                    .values(
                        post_id=post_id,
                        started_at=datetime.now().isoformat(),
                        status=agg
                    )
                    .on_conflict_do_update(
                        index_elements=["post_id"],
                        set_={"status": agg}
                    )
                )

            session.commit()