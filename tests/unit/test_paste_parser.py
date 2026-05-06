"""Unit tests for the paste-and-parse service."""

from __future__ import annotations

from events_app.services import paste_parser


def test_parse_launch_full_format() -> None:
    text = (
        "8b6b / Launch / LM-4C (68761) / OBJECT A (DQ 2) (68760) / "
        "Jiuquan, China / 17 Apr 26 / ~0410 UTC / SSO"
    )
    out = paste_parser.parse_launch_title(text)
    assert out["ref"] == "8b6b"
    assert out["vehicle"] == "LM-4C"
    assert out["vehicle_satno"] == "68761"
    assert out["payload"] == "OBJECT A (DQ 2)"
    assert out["payload_satno"] == "68760"
    assert out["site"] == "Jiuquan, China"
    assert out["date"] == "17 Apr 26"
    assert out["time_utc"] == "~0410 UTC"
    assert out["orbit"] == "SSO"


def test_parse_launch_without_keyword() -> None:
    """The literal 'Launch' token is optional."""
    text = "8b6b / LM-4C (68761) / OBJECT A (68760) / Kennedy / 17 Apr 26 / 0410 / LEO"
    out = paste_parser.parse_launch_title(text)
    assert out["vehicle"] == "LM-4C"
    assert out["payload"] == "OBJECT A"
    assert out["orbit"] == "LEO"


def test_parse_launch_empty_input_returns_empty_dict() -> None:
    assert paste_parser.parse_launch_title("") == {}
    assert paste_parser.parse_launch_title("   ") == {}


def test_parse_launch_no_slashes_returns_empty_dict() -> None:
    assert paste_parser.parse_launch_title("just some text") == {}


def test_parse_launch_partial_input() -> None:
    """Missing fields should not appear in the result dict."""
    out = paste_parser.parse_launch_title("REF-1 / Launch / Falcon")
    assert out["ref"] == "REF-1"
    assert out["vehicle"] == "Falcon"
    assert "site" not in out
    assert "orbit" not in out


def test_parse_event_full_format() -> None:
    text = "D:82de / VERBALS ONLY / State Update / 65546, 53370 / 17 - 24Apr2359z / LEO"
    out = paste_parser.parse_event_title(text)
    assert out["ref"] == "D:82de"
    assert out["caveats"] == "VERBALS ONLY"
    assert out["description"] == "State Update"
    assert "65546" in out["object_satnos"]
    assert out["time_window"] == "17 - 24Apr2359z"
    assert out["orbit"] == "LEO"


def test_parse_event_empty() -> None:
    assert paste_parser.parse_event_title("") == {}


def test_schema_constants_present() -> None:
    """Tooling depends on these strings; sentry test."""
    assert "/" in paste_parser.LAUNCH_SCHEMA
    assert "/" in paste_parser.EVENT_SCHEMA
    assert "Vehicle" in paste_parser.LAUNCH_SCHEMA
    assert "Caveats" in paste_parser.EVENT_SCHEMA
