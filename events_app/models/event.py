"""Event entry ORM model.

Events carry handling caveats and an object list in addition to the
standard tracking columns shared with Launches.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from events_app.models.base import AuditMixin, Base


class Event(Base, AuditMixin):
    """An event entry."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    ref: Mapped[str | None] = mapped_column(String(32), index=True)
    caveats: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(String(256))
    # Comma-separated list of SATNOs - kept verbatim to preserve operator notation
    object_satnos: Mapped[str | None] = mapped_column(Text)
    time_window: Mapped[str | None] = mapped_column(String(128))
    orbit: Mapped[str | None] = mapped_column(String(32), index=True)

    happened: Mapped[str | None] = mapped_column(Text)
    next_type: Mapped[str | None] = mapped_column(String(128))
    next_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    ap_km: Mapped[str | None] = mapped_column(String(32))
    pe_km: Mapped[str | None] = mapped_column(String(32))
    ascending_node: Mapped[str | None] = mapped_column(String(64))
    descending_node: Mapped[str | None] = mapped_column(String(64))
    notes: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (Index("ix_events_next_dt_orbit", "next_datetime", "orbit"),)

    def __repr__(self) -> str:
        """Return a developer-friendly representation."""
        return f"<Event id={self.id} ref={self.ref!r} desc={self.description!r}>"
