from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.ext.mutable import MutableList
from sqlalchemy import String, Integer, Text, JSON, ForeignKey, UniqueConstraint
from datetime import datetime, timezone
from typing import Optional


class Base(DeclarativeBase):
    pass


class ProcessedPostDB(Base):
    __tablename__ = "processed_posts"

    post_id: Mapped[str] = mapped_column(String, primary_key=True)

    meta: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    #payload_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    started_at: Mapped[str] = mapped_column(String, nullable=False)  # ISO datetime
    finished_at: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # ISO datetime or null

    # relationship to channel results
    channel_results: Mapped[list["ChannelResultDB"]] = relationship(
        back_populates="post",
        cascade="all, delete-orphan",
        lazy="selectin"
    )


class ChannelResultDB(Base):
    __tablename__ = "channel_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[str] = mapped_column(ForeignKey("processed_posts.post_id", ondelete="CASCADE"), nullable=False)
    chat_id: Mapped[str] = mapped_column(String, nullable=False)

    attempts: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String, nullable=False)
    tg_message_ids: Mapped[Optional[list]] = mapped_column(MutableList.as_mutable(JSON), nullable=True)  # list of message ids
    error: Mapped[Optional[str]] = mapped_column(Text)

    payload_results: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)  # list of payload-result dicts

    created_at: Mapped[str] = mapped_column(String, default=lambda: datetime.now(timezone.utc).isoformat())

    post: Mapped["ProcessedPostDB"] = relationship(back_populates="channel_results")

    __table_args__ = (
        UniqueConstraint("post_id", "chat_id"),
    )
