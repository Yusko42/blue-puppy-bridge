from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Integer, Text, JSON, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime


class Base(DeclarativeBase):
    pass


class ProcessedPostDB(Base):
    __tablename__ = "processed_posts"

    post_id: Mapped[str] = mapped_column(String, primary_key=True)
    started_at: Mapped[str] = mapped_column(String, nullable=False)
    finished_at: Mapped[str] = mapped_column(String, nullable=True)

    attempts: Mapped[int] = mapped_column(Integer, default=0)
    payload_hash: Mapped[str | None] = mapped_column(String, nullable=True)

    status: Mapped[str | None] = mapped_column(String, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # relationship to channel results
    channel_results: Mapped[list["ChannelResultDB"]] = relationship(
        back_populates="post",
        cascade="all, delete-orphan",
        lazy="selectin"
    )


class ChannelResultDB(Base):
    __tablename__ = "channel_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[str] = mapped_column(ForeignKey("processed_posts.post_id"), nullable=False)
    chat_id: Mapped[str] = mapped_column(String, nullable=False)

    status: Mapped[str] = mapped_column(String, nullable=False)
    tg_message_id: Mapped[str | None] = mapped_column(String)
    error: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[str] = mapped_column(String, default=lambda: datetime.utcnow().isoformat())

    post: Mapped["ProcessedPostDB"] = relationship(back_populates="channel_results")

    __table_args__ = (
        UniqueConstraint("post_id", "chat_id"),
    )
