"""Launch entry ORM model.

Columns mirror the structured Excel format produced by the HTML prototype
and the desktop exporter, ensuring round-trip compatibility.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from events_app.models.base import AuditMixin, Base


class Launch(Base, AuditMixin):
    """A launch entry."""

    __tablename__ = "launches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Identifier and timing - all freeform to preserve operator notes.
    ref: Mapped[str | None] = mapped_column(String(32), index=True)
    date: Mapped[str | None] = mapped_column(String(32))
    time_utc: Mapped[str | None] = mapped_column(String(32))

    # Vehicle and payload
    vehicle: Mapped[str | None] = mapped_column(String(128))
    vehicle_satno: Mapped[str | None] = mapped_column(String(32), index=True)
    payload: Mapped[str | None] = mapped_column(String(256))
    payload_satno: Mapped[str | None] = mapped_column(String(32), index=True)

    # Site and orbit
    site: Mapped[str | None] = mapped_column(String(256))
    orbit: Mapped[str | None] = mapped_column(String(32), index=True)

    # Tracking
    happened: Mapped[str | None] = mapped_column(Text)
    next_type: Mapped[str | None] = mapped_column(String(128))
    next_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    ap_km: Mapped[str | None] = mapped_column(String(32))
    pe_km: Mapped[str | None] = mapped_column(String(32))
    ascending_node: Mapped[str | None] = mapped_column(String(64))
    descending_node: Mapped[str | None] = mapped_column(String(64))
    notes: Mapped[str | None] = mapped_column(Text)

    # Composite index for the common "what's next" query
    __table_args__ = (Index("ix_launches_next_dt_orbit", "next_datetime", "orbit"),)

    def __repr__(self) -> str:
        """Return a developer-friendly representation."""
        return f"<Launch id={self.id} ref={self.ref!r} payload={self.payload!r}>"
