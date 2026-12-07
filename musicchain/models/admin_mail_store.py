"""Admin mailbox — inbound + outbound messages for @musicchaini3.com addresses."""

from __future__ import annotations

from datetime import datetime

from extensions import db
from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column


class AdminMailMessage(db.Model):
    __tablename__ = "admin_mail_message"
    __table_args__ = (
        Index("idx_admin_mail_direction", "direction"),
        Index("idx_admin_mail_mailbox", "mailbox_key"),
        Index("idx_admin_mail_created", "created_at"),
        Index("idx_admin_mail_external", "external_id"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    direction: Mapped[str] = mapped_column(db.String(16), nullable=False)  # inbound | outbound
    mailbox_key: Mapped[str] = mapped_column(db.String(32), nullable=False)
    mailbox_address: Mapped[str] = mapped_column(db.String(255), nullable=False)
    from_address: Mapped[str] = mapped_column(db.String(255), nullable=False)
    to_addresses: Mapped[list] = mapped_column(db.JSON, nullable=False, default=list)
    cc_addresses: Mapped[list] = mapped_column(db.JSON, nullable=False, default=list)
    subject: Mapped[str] = mapped_column(db.String(512), nullable=False, default="")
    body_text: Mapped[str] = mapped_column(db.Text, nullable=False, default="")
    body_html: Mapped[str | None] = mapped_column(db.Text, nullable=True)
    provider: Mapped[str] = mapped_column(db.String(32), nullable=False, default="smtp")
    external_id: Mapped[str | None] = mapped_column(db.String(128), nullable=True)
    message_id: Mapped[str | None] = mapped_column(db.String(255), nullable=True)
    in_reply_to: Mapped[str | None] = mapped_column(db.String(255), nullable=True)
    thread_key: Mapped[str | None] = mapped_column(db.String(128), nullable=True)
    status: Mapped[str] = mapped_column(db.String(24), nullable=False, default="received")
    is_read: Mapped[bool] = mapped_column(db.Boolean, nullable=False, default=False)
    sent_by_user_id: Mapped[int | None] = mapped_column(db.BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)
    meta_json: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)

    def to_dict(self, *, include_body: bool = True) -> dict:
        preview = (self.body_text or "")[:280]
        data = {
            "id": int(self.id),
            "direction": self.direction,
            "mailbox_key": self.mailbox_key,
            "mailbox_address": self.mailbox_address,
            "from_address": self.from_address,
            "to_addresses": self.to_addresses or [],
            "cc_addresses": self.cc_addresses or [],
            "subject": self.subject or "",
            "preview": preview,
            "provider": self.provider,
            "external_id": self.external_id,
            "message_id": self.message_id,
            "in_reply_to": self.in_reply_to,
            "thread_key": self.thread_key,
            "status": self.status,
            "is_read": bool(self.is_read),
            "sent_by_user_id": self.sent_by_user_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_body:
            data["body_text"] = self.body_text or ""
            data["body_html"] = self.body_html
            data["meta"] = self.meta_json or {}
        return data
