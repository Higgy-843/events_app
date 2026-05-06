"""Paste-and-parse service.

Converts a slash-delimited title from the operations workflow into a
field dict suitable for populating a form. Reuses the importer's parsers
so the slash format has a single source of truth.
"""

from __future__ import annotations

from typing import TypedDict

from events_app.services.excel_import import _parse_legacy_event, _parse_legacy_launch

LAUNCH_SCHEMA = "Ref / Launch / Vehicle (SATNO) / Payload (SATNO) / Site / Date / Time / Orbit"
EVENT_SCHEMA = "Ref / Caveats / Description / Object SATNOs / Time Window / Orbit"


class LaunchFields(TypedDict, total=False):
    """Typed shape of a parsed launch dict."""

    ref: str
    date: str
    time_utc: str
    vehicle: str
    vehicle_satno: str
    payload: str
    payload_satno: str
    site: str
    orbit: str


class EventFields(TypedDict, total=False):
    """Typed shape of a parsed event dict."""

    ref: str
    caveats: str
    description: str
    object_satnos: str
    time_window: str
    orbit: str


def parse_launch_title(text: str) -> LaunchFields:
    """Parse a slash-delimited launch title into form-fillable fields.

    Returns an empty dict if the input is empty or contains no slashes.
    """
    if not text or "/" not in text:
        return LaunchFields()
    parts = [p.strip() for p in text.split("/")]
    obj = _parse_legacy_launch(parts)
    out: LaunchFields = {}
    if obj.ref:
        out["ref"] = obj.ref
    if obj.date:
        out["date"] = obj.date
    if obj.time_utc:
        out["time_utc"] = obj.time_utc
    if obj.vehicle:
        out["vehicle"] = obj.vehicle
    if obj.vehicle_satno:
        out["vehicle_satno"] = obj.vehicle_satno
    if obj.payload:
        out["payload"] = obj.payload
    if obj.payload_satno:
        out["payload_satno"] = obj.payload_satno
    if obj.site:
        out["site"] = obj.site
    if obj.orbit:
        out["orbit"] = obj.orbit
    return out


def parse_event_title(text: str) -> EventFields:
    """Parse a slash-delimited event title into form-fillable fields."""
    if not text or "/" not in text:
        return EventFields()
    parts = [p.strip() for p in text.split("/")]
    obj = _parse_legacy_event(parts)
    out: EventFields = {}
    if obj.ref:
        out["ref"] = obj.ref
    if obj.caveats:
        out["caveats"] = obj.caveats
    if obj.description:
        out["description"] = obj.description
    if obj.object_satnos:
        out["object_satnos"] = obj.object_satnos
    if obj.time_window:
        out["time_window"] = obj.time_window
    if obj.orbit:
        out["orbit"] = obj.orbit
    return out
