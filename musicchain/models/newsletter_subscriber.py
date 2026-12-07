"""Public newsletter subscribers (blog signups + API)."""

from __future__ import annotations

from datetime import datetime

from extensions import db
from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column


class NewsletterSubscriber(db.Model):
    __tablename__ = "newsletter_subscriber"
    __table_args__ = (
        Index("idx_newsletter_sub_email", "email"),
        Index("idx_newsletter_sub_active", "unsubscribed_at"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(db.String(255), nullable=False, unique=True)
    user_id: Mapped[int | None] = mapped_column(db.BigInteger, nullable=True)
    source: Mapped[str] = mapped_column(db.String(32), nullable=False, default="api")
    subscribed_at: Mapped[datetime] = mapped_column(
        db.DateTime, nullable=False, default=datetime.utcnow
    )
    unsubscribed_at: Mapped[datetime | None] = mapped_column(db.DateTime, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": int(self.id),
            "email": self.email,
            "user_id": self.user_id,
            "source": self.source,
            "subscribed_at": self.subscribed_at.isoformat() if self.subscribed_at else None,
            "unsubscribed_at": (
                self.unsubscribed_at.isoformat() if self.unsubscribed_at else None
            ),
            "active": self.unsubscribed_at is None,
        }
