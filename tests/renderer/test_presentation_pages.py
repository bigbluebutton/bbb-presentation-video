# SPDX-FileCopyrightText: 2026 BigBlueButton Inc. and by respective authors
#
# SPDX-License-Identifier: GPL-3.0-or-later

from fractions import Fraction
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import cairo
from packaging.version import Version

from bbb_presentation_video.events import PresentationEvent, SlideEvent
from bbb_presentation_video.events.helpers import Size
from bbb_presentation_video.renderer.presentation import PresentationRenderer

PRESENTATION = "pres-1"
OTHER = "pres-2"
PAGE_1 = "4f0c1a3a-0000-4000-8000-000000000001"
PAGE_2 = "4f0c1a3a-0000-4000-8000-000000000002"
INSERTED = "4f0c1a3a-0000-4000-8000-00000000000f"

# The pages of the presentation's pdf, and the size of the inserted page; each
# page has its own size so that the page drawn can be told from its size.
DECK_SIZES = [(100.0, 100.0), (200.0, 100.0)]
INSERTED_SIZE = (300.0, 200.0)


def write_pdf(filename: Path, sizes: Sequence[Tuple[float, float]]) -> None:
    filename.parent.mkdir(parents=True, exist_ok=True)
    surface = cairo.PDFSurface(str(filename), *sizes[0])
    ctx = cairo.Context(surface)
    for width, height in sizes:
        surface.set_size(width, height)
        ctx.show_page()
    surface.finish()


def write_deck(directory: Path, presentation: str = PRESENTATION) -> Path:
    deck = directory / "presentation" / presentation
    write_pdf(deck / f"{presentation}.pdf", DECK_SIZES)
    return deck


def renderer(
    directory: Path, page_ids: Dict[str, List[str]]
) -> PresentationRenderer[cairo.ImageSurface]:
    ctx = cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24, 64, 48))
    return PresentationRenderer(
        ctx,
        str(directory),
        Size(64.0, 48.0),
        hide_logo=True,
        tldraw_whiteboard=True,
        bbb_version=Version("3.0.0"),
        page_ids=page_ids,
    )


def share(r: PresentationRenderer[cairo.ImageSurface], presentation: str) -> None:
    event: PresentationEvent = {
        "name": "presentation",
        "timestamp": Fraction(0),
        "pod_id": "DEFAULT_PRESENTATION_POD",
        "presentation": presentation,
    }
    r.update_presentation(event)


def goto(r: PresentationRenderer[cairo.ImageSurface], slide: int) -> None:
    event: SlideEvent = {
        "name": "slide",
        "timestamp": Fraction(0),
        "pod_id": "DEFAULT_PRESENTATION_POD",
        "slide": slide,
        "page_id": None,
    }
    r.update_slide(event)


def page_size_at(
    r: PresentationRenderer[cairo.ImageSurface], slide: int
) -> Tuple[float, float]:
    goto(r, slide)
    r.finalize_frame()
    assert r.page_size is not None
    return (r.page_size.width, r.page_size.height)


def test_an_inserted_page_is_drawn_from_its_own_pdf(tmp_path: Path) -> None:
    deck = write_deck(tmp_path)
    write_pdf(deck / "pages" / f"page-{INSERTED}.pdf", [INSERTED_SIZE])
    r = renderer(tmp_path, {PRESENTATION: [PAGE_1, PAGE_2, INSERTED]})
    share(r, PRESENTATION)
    assert page_size_at(r, 2) == INSERTED_SIZE
    # The pages without their own pdf come from the presentation's pdf.
    assert page_size_at(r, 1) == DECK_SIZES[1]


def test_a_page_with_its_own_pdf_is_drawn_from_it(tmp_path: Path) -> None:
    deck = write_deck(tmp_path)
    write_pdf(deck / "pages" / f"page-{PAGE_2}.pdf", [INSERTED_SIZE])
    r = renderer(tmp_path, {PRESENTATION: [PAGE_1, PAGE_2]})
    share(r, PRESENTATION)
    assert page_size_at(r, 1) == INSERTED_SIZE


def test_without_page_ids_pages_come_from_the_presentation_pdf(
    tmp_path: Path,
) -> None:
    write_deck(tmp_path)
    r = renderer(tmp_path, {})
    share(r, PRESENTATION)
    assert page_size_at(r, 1) == DECK_SIZES[1]
    goto(r, 2)
    r.finalize_frame()
    assert r.page is None


def test_a_page_id_that_is_not_a_uuid_names_no_file(tmp_path: Path) -> None:
    deck = write_deck(tmp_path)
    not_an_id = "../../other"
    write_pdf(deck / "pages" / f"page-{not_an_id}.pdf", [INSERTED_SIZE])
    r = renderer(tmp_path, {PRESENTATION: [PAGE_1, not_an_id]})
    share(r, PRESENTATION)
    assert page_size_at(r, 1) == DECK_SIZES[1]


def test_sharing_a_presentation_again_returns_to_its_page(tmp_path: Path) -> None:
    deck = write_deck(tmp_path)
    write_deck(tmp_path, OTHER)
    write_pdf(deck / "pages" / f"page-{INSERTED}.pdf", [INSERTED_SIZE])
    r = renderer(tmp_path, {PRESENTATION: [PAGE_1, PAGE_2, INSERTED]})
    share(r, PRESENTATION)
    assert page_size_at(r, 2) == INSERTED_SIZE
    share(r, OTHER)
    r.finalize_frame()
    assert r.page_size == Size(*DECK_SIZES[0])
    share(r, PRESENTATION)
    r.finalize_frame()
    assert r.page_size == Size(*INSERTED_SIZE)
