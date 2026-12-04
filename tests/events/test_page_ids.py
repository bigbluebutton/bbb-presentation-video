# SPDX-FileCopyrightText: 2026 BigBlueButton Inc. and by respective authors
#
# SPDX-License-Identifier: GPL-3.0-or-later

from pathlib import Path
from typing import Any, List, Optional, Tuple

from bbb_presentation_video.events import EventsInfo, parse_events

PRESENTATION = "pres-1"
PAGE_1 = "4f0c1a3a-0000-4000-8000-000000000001"
PAGE_2 = "4f0c1a3a-0000-4000-8000-000000000002"
INSERTED = "4f0c1a3a-0000-4000-8000-00000000000f"

EVENTS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<recording bbb_version="3.0.0">
  <metadata isBreakout="false" meetingId="m-1"/>
  {events}
</recording>
"""


def conversion(timestamp: int, page_ids: str = "") -> str:
    ids = f"<pageIds>{page_ids}</pageIds>" if page_ids else ""
    return f"""<event timestamp="{timestamp}" module="PRESENTATION" eventname="ConversionCompletedEvent">
    <presentationName>{PRESENTATION}</presentationName>
    <originalFilename>deck.pdf</originalFilename>
    <podId>DEFAULT_PRESENTATION_POD</podId>
    {ids}
  </event>"""


def share(timestamp: int) -> str:
    return f"""<event timestamp="{timestamp}" module="PRESENTATION" eventname="SharePresentationEvent">
    <presentationName>{PRESENTATION}</presentationName>
    <podId>DEFAULT_PRESENTATION_POD</podId>
  </event>"""


def insert(timestamp: int, page_ids: str) -> str:
    return f"""<event timestamp="{timestamp}" module="PRESENTATION" eventname="PresentationPagesInsertedEvent">
    <presentationName>{PRESENTATION}</presentationName>
    <podId>DEFAULT_PRESENTATION_POD</podId>
    <pageIds>{page_ids}</pageIds>
  </event>"""


def goto(timestamp: int, slide: int, page_id: Optional[str] = None) -> str:
    id_element = f"<id>{page_id}</id>" if page_id else ""
    return f"""<event timestamp="{timestamp}" module="PRESENTATION" eventname="GotoSlideEvent">
    <presentationName>{PRESENTATION}</presentationName>
    <podId>DEFAULT_PRESENTATION_POD</podId>
    <slide>{slide}</slide>
    {id_element}
  </event>"""


def add_shape(timestamp: int, slide: int, page_id: Optional[str] = None) -> str:
    id_element = f"<whiteboardId>{page_id}</whiteboardId>" if page_id else ""
    return f"""<event timestamp="{timestamp}" module="WHITEBOARD" eventname="AddTldrawShapeEvent">
    <presentation>{PRESENTATION}</presentation>
    <pageNumber>{slide}</pageNumber>
    <shapeId>shape:{timestamp}</shapeId>
    <userId>w_1</userId>
    <shapeData>{{}}</shapeData>
    {id_element}
  </event>"""


def cursor(timestamp: int, slide: int, page_id: Optional[str] = None) -> str:
    id_element = f"<whiteboardId>{page_id}</whiteboardId>" if page_id else ""
    return f"""<event timestamp="{timestamp}" module="WHITEBOARD" eventname="WhiteboardCursorMoveEvent">
    <presentation>{PRESENTATION}</presentation>
    <pageNumber>{slide}</pageNumber>
    <xOffset>10</xOffset>
    <yOffset>10</yOffset>
    <userId>w_1</userId>
    {id_element}
  </event>"""


def parse(directory: Path, *events: str) -> EventsInfo:
    (directory / "events.xml").write_text(EVENTS_XML.format(events="\n".join(events)))
    return parse_events(str(directory))


def slides_of(info: EventsInfo) -> List[Tuple[str, Any]]:
    return [
        (e["name"], e.get("slide"))
        for e in info.events
        if e["name"] in ("slide", "tldraw.add_shape", "cursor_v2")
    ]


def test_pages_keep_their_number_across_an_insert(tmp_path: Path) -> None:
    """An inserted page takes the number after every known page, and the page it
    displaced keeps its own, while the recorded page numbers say otherwise."""
    info = parse(
        tmp_path,
        conversion(1000, f"{PAGE_1},{PAGE_2}"),
        share(1100),
        goto(1200, 1, PAGE_2),
        add_shape(1300, 1, PAGE_2),
        goto(1400, 0, PAGE_1),
        insert(1500, f"{PAGE_1},{INSERTED},{PAGE_2}"),
        goto(1600, 1, INSERTED),
        add_shape(1700, 1, INSERTED),
        cursor(1750, 1, INSERTED),
        goto(1800, 2, PAGE_2),
        add_shape(1900, 2, PAGE_2),
    )
    assert slides_of(info) == [
        ("slide", 1),
        ("tldraw.add_shape", 1),
        ("slide", 0),
        ("slide", 2),
        ("tldraw.add_shape", 2),
        ("cursor_v2", 2),
        ("slide", 1),
        ("tldraw.add_shape", 1),
    ]
    assert info.page_ids == {PRESENTATION: [PAGE_1, PAGE_2, INSERTED]}


def test_the_insert_is_not_an_event_for_the_renderers(
    tmp_path: Path, capsys: Any
) -> None:
    info = parse(
        tmp_path,
        conversion(1000, f"{PAGE_1},{PAGE_2}"),
        share(1100),
        insert(1500, f"{PAGE_1},{INSERTED},{PAGE_2}"),
    )
    assert [e["name"] for e in info.events] == ["record", "presentation"]
    assert "Unknown event" not in capsys.readouterr().out


def test_an_insert_numbers_only_the_pages_it_adds(tmp_path: Path) -> None:
    """Each insert lists every page of the presentation; the known ones keep their number."""
    second = "4f0c1a3a-0000-4000-8000-000000000010"
    info = parse(
        tmp_path,
        conversion(1000, f"{PAGE_1},{PAGE_2}"),
        insert(1500, f"{PAGE_1},{INSERTED},{PAGE_2}"),
        insert(1600, f"{second},{PAGE_1},{INSERTED},{PAGE_2}"),
        goto(1700, 0, second),
    )
    assert slides_of(info) == [("slide", 3)]
    assert info.page_ids == {PRESENTATION: [PAGE_1, PAGE_2, INSERTED, second]}


def test_the_last_conversion_of_a_presentation_wins(tmp_path: Path) -> None:
    info = parse(
        tmp_path,
        conversion(1000, f"{PAGE_2},{PAGE_1}"),
        conversion(1500, f"{PAGE_1},{PAGE_2}"),
        goto(1600, 0, PAGE_2),
    )
    assert slides_of(info) == [("slide", 1)]
    assert info.page_ids == {PRESENTATION: [PAGE_1, PAGE_2]}


def test_a_recording_without_page_ids_keeps_the_recorded_numbers(
    tmp_path: Path,
) -> None:
    """Older recordings have a ConversionCompletedEvent without pageIds and events
    without page ids."""
    info = parse(
        tmp_path,
        conversion(1000),
        share(1100),
        goto(1200, 3),
        add_shape(1300, 3),
        cursor(1400, 3),
    )
    assert slides_of(info) == [
        ("slide", 3),
        ("tldraw.add_shape", 3),
        ("cursor_v2", 3),
    ]
    assert info.page_ids == {}


def test_an_unknown_page_id_keeps_the_recorded_number(tmp_path: Path) -> None:
    """Ids not listed for the presentation, like the composite "<presentation>/<number>"
    whiteboard ids of some older versions, leave the event as recorded."""
    info = parse(
        tmp_path,
        conversion(1000, f"{PAGE_1},{PAGE_2}"),
        goto(1200, 4, INSERTED),
        add_shape(1300, 4, f"{PRESENTATION}/5"),
    )
    assert slides_of(info) == [("slide", 4), ("tldraw.add_shape", 4)]
