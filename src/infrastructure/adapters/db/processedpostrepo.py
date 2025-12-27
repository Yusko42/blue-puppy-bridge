from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert

from datetime import datetime, timezone
from typing import Optional

from infrastructure.adapters.db.models.models import ProcessedPostDB, ChannelResultDB
from domain.entities.processedpost import ProcessedPost, ChannelResult, PayloadResult
from domain.entities.enum_source import Status, ChannelResultStatus
from domain.ports.i_processedpostrepo import IProcessedPostRepository

from sqlalchemy.exc import OperationalError, IntegrityError
import time

class ProcessedPostRepository(IProcessedPostRepository):
    def __init__(self, session_factory):
        self._session_factory = session_factory

    def create_tables(self):
        from infrastructure.adapters.db.models.models import Base
        with self._session_factory() as s:
            Base.metadata.create_all(s.bind)

    def insert_if_not_exists(self, post_id: str) -> bool:
        """
        Returns True if inserted (this process "owns" processing), False if it already existed.
        """
        print("test 1")
        with self._session_factory() as session:
            print("test ")
            now = datetime.now(timezone.utc).isoformat()

            stmt = (
                insert(ProcessedPostDB)
                .values(
                    post_id=post_id,
                    started_at=now,
                    finished_at=None,
                    status=Status.PROCESSING.value,
                )
                .on_conflict_do_nothing(index_elements=["post_id"])
            )
            res = session.execute(stmt)
            session.commit()

            return res.rowcount == 1

    def load(self, post_id: str) -> Optional[ProcessedPost]:
        """Load DB -> domain ProcessedPost (with ChannelResult and PayloadResult)."""
        with self._session_factory() as session:
            q = session.execute(
                select(ProcessedPostDB)
                .where(ProcessedPostDB.post_id == post_id)
            ).scalar_one_or_none()

            if not q:
                return None

            # Load domain model
            pp = ProcessedPost(q.post_id)
            try:
                pp.started_at = datetime.fromisoformat(q.started_at) if q.started_at else None
            except Exception:
                pp.started_at = q.started_at  # fallback to raw if format unknown
            if q.finished_at:
                try:
                    pp.finished_at = datetime.fromisoformat(q.finished_at)
                except Exception:
                    pp.finished_at = q.finished_at

            pp.status = Status(q.status) if q.status else Status.PENDING
            pp.last_error = q.last_error

            # channel results
            for ch_db in q.channel_results:
                ch = ChannelResult(
                    channel_id=ch_db.chat_id,
                    status=ChannelResultStatus(ch_db.status) if ch_db.status else ChannelResultStatus.PENDING,
                    attempts=ch_db.attempts or 0,
                    last_error=ch_db.error
                )
                # message ids
                if ch_db.tg_message_ids:
                    # assume it's a list
                    ch.message_ids = list(dict.fromkeys(ch_db.tg_message_ids))  # uniq preserve order

                # payload results
                if ch_db.payload_results:
                    for pr in ch_db.payload_results:
                        sent_at = None
                        if pr.get("sent_at"):
                            try:
                                sent_at = datetime.fromisoformat(pr.get("sent_at"))
                            except Exception:
                                sent_at = pr.get("sent_at")
                        p = PayloadResult(
                            payload_index=pr["payload_index"],
                            success=pr.get("success", False),
                            message_id=pr.get("message_id"),
                            error=pr.get("error"),
                            sent_at=sent_at
                        )
                        ch.payload_results.append(p)

                pp.channel_results[ch.channel_id] = ch


            return pp

    def save(self, pp: ProcessedPost):
        """Save domain ProcessedPost -> DB (merge correctly, idempotent)."""
        max_retries = 3
        backoff = 0.05
        for attempt in range(max_retries):
            try:

                with self._session_factory() as session:
                    with session.begin():
                        # upsert processed_posts
                        stmt = (
                            insert(ProcessedPostDB)
                            .values(
                                post_id=pp.post_id,
                                started_at=pp.started_at.isoformat() if pp.started_at else datetime.now(timezone.utc).isoformat(),
                                finished_at=pp.finished_at.isoformat() if pp.finished_at else None,
                                status=pp.status.value if pp.status else Status.PENDING.value,
                                last_error=pp.last_error,
                            )
                            .on_conflict_do_update(
                                index_elements=["post_id"],
                                set_={
                                    "started_at": pp.started_at.isoformat() if pp.started_at else ProcessedPostDB.started_at,
                                    "finished_at": pp.finished_at.isoformat() if pp.finished_at else ProcessedPostDB.finished_at,
                                    "status": pp.status.value if pp.status else ProcessedPostDB.status,
                                    "last_error": pp.last_error,
                                }
                            )
                        )
                        session.execute(stmt)

                        for ch in pp.channel_results.values():
                            # load existing channel row if any
                            existing = session.execute(
                                select(ChannelResultDB).where(
                                    ChannelResultDB.post_id == pp.post_id,
                                    ChannelResultDB.chat_id == ch.channel_id
                                )
                            ).scalar_one_or_none()

                            if not existing:
                                # create new channel row
                                ch_db = ChannelResultDB(
                                    post_id=pp.post_id,
                                    chat_id=ch.channel_id,
                                    status=ch.status.value,
                                    attempts=ch.attempts,
                                    tg_message_ids=list(ch.message_ids) if getattr(ch, "message_ids", None) else [],
                                    payload_results=[
                                        {
                                            "payload_index": p.payload_index,
                                            "success": p.success,
                                            "message_id": p.message_id,
                                            "error": p.error,
                                            "sent_at": p.sent_at.isoformat() if p.sent_at else None
                                        } for p in getattr(ch, "payload_results", [])
                                    ] if getattr(ch, "payload_results", None) else [],
                                    error=ch.last_error
                                )
                                session.add(ch_db)
                                session.flush()
                            else:
                                # merge into existing: message ids
                                existing_mids = existing.tg_message_ids or []
                                incoming_mids = getattr(ch, "message_ids", []) or []
                                # append only new message ids preserving order
                                for m in incoming_mids:
                                    if m not in existing_mids:
                                        existing_mids.append(m)
                                existing.tg_message_ids = existing_mids

                                # merge payload_results by payload_index (idempotent)
                                existing_prs = {p["payload_index"]: p for p in (existing.payload_results or [])}
                                updated_pr_list = list(existing_prs.values())

                                for pr in getattr(ch, "payload_results", []) or []:
                                    if pr.payload_index in existing_prs:
                                        # already stored -> skip (idempotency)
                                        continue
                                    # else add new
                                    pr_dict = {
                                        "payload_index": pr.payload_index,
                                        "success": pr.success,
                                        "message_id": pr.message_id,
                                        "error": pr.error,
                                        "sent_at": pr.sent_at.isoformat() if pr.sent_at else None
                                    }
                                    updated_pr_list.append(pr_dict)
                                    # increment attempts if failure
                                    if not pr.success:
                                        existing.attempts = (existing.attempts or 0) + 1

                                existing.payload_results = updated_pr_list

                                # update status and last_error if present
                                existing.status = ch.status.value
                                if ch.last_error:
                                    existing.error = ch.last_error

                                existing.attempts = ch.attempts if ch.attempts is not None else existing.attempts
            except (IntegrityError, OperationalError) as e:
                if attempt + 1 == max_retries:
                    raise
                time.sleep(backoff * (attempt + 1))
            except Exception:
                # не скрываем прочие ошибки — пробрасываем, чтобы внешняя логика знала
                raise

    #  Helper for single result 
    def mark_channel_result(
        self, post_id: str, chat_id: str,
        status: ChannelResultStatus,
        msg_id: Optional[str] = None, error: Optional[str] = None
    ):
        self._update_channel_and_recompute(post_id, chat_id, status, msg_id, error)

    def _update_channel_and_recompute(self, post_id: str, chat_id: str, 
                                      status: ChannelResultStatus, msg_id: Optional[str], 
                                      error: Optional[str]):
        with self._session_factory() as session:
            with session.begin():
                # Upsert channel_results
                stmt = (
                    insert(ChannelResultDB)
                    .values(
                        post_id=post_id,
                        chat_id=chat_id,
                        status=status.value,
                        attempts=0,
                        tg_message_ids=[msg_id] if msg_id else [],
                        payload_results=[],
                        error=error,
                        created_at=datetime.now(timezone.utc).isoformat()
                    )
                    .on_conflict_do_update(
                        index_elements=["post_id", "chat_id"],
                        set_={
                            "status": status.value,
                            "tg_message_ids": (ChannelResultDB.tg_message_ids + [msg_id]) if msg_id else ChannelResultDB.tg_message_ids,
                            "error": error,
                            "created_at": datetime.now(timezone.utc).isoformat()
                        }
                    )
                )
                session.execute(stmt)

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
                    agg = Status.PENDING.value
                elif (ChannelResultStatus.OK.value in statuses and ChannelResultStatus.FAILED.value in statuses) or (ChannelResultStatus.PARTIAL.value in statuses):
                    agg = Status.PARTIAL.value
                else:
                    agg = Status.PROCESSING.value

                # update processed_post status (and attempts if failed)
                if status == ChannelResultStatus.FAILED:
                    session.execute(
                        insert(ProcessedPostDB)
                        .values(
                            post_id=post_id,
                            started_at=datetime.now(timezone.utc).isoformat(),
                            attempts=1,
                            status=agg,
                            last_error=error
                        )
                        .on_conflict_do_update(
                            index_elements=["post_id"],
                            set_={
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
                            started_at=datetime.now(timezone.utc).isoformat(),
                            status=agg
                        )
                        .on_conflict_do_update(
                            index_elements=["post_id"],
                            set_={"status": agg}
                        )
                    )