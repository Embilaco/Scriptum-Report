"""``width``, ``height`` and ``scale`` of a picture in a slide's own placeholder.

docs/rdf.md, *Pictures*, says the three set the size. They did for a template
added at a marker, but a picture filled straight into the slide's own
``<image:...>`` box took the size of the box whatever the document asked for,
without a word. A size the *tag* gives was read, and put the picture into the
slide's top left corner instead of its box.
"""

import shutil
import sys
from pathlib import Path

import pytest

pptx = pytest.importorskip("pptx")
from pptx.enum.shapes import MSO_SHAPE_TYPE

THIS_DIR = Path(__file__).resolve().parent
CASE_ROOT = THIS_DIR.parent
if str(CASE_ROOT) not in sys.path:
    sys.path.append(str(CASE_ROOT))

from _setup_pptx_basic import *
from common_case import EMU_PER_CM, size_cm

HEAD = """_scriptum_:
  version: 5
  documenttype: pptx
  datadir: ./data
_content_:
"""

#: curve_test.png is 1200 x 800, so three to two
PICTURE = """  - TitleSlide:
      - image:main_model: {{file: curve_test.png{size}}}
"""

VIDEO = """  - ResultsAnimation:
      - video:general:
          {{file: world_avi.mp4, image:poster: {{file: curve_test.png}}{size}}}
"""

#: the box <image:main_model/> stands in on the layout TitleSlide
BOX_CENTRE = (13.64, 8.09)
#: and the picture as large as fits into it, which is what no size asks for
FITTED = (9.16, 6.11)


def build(tmp_path, monkeypatch, body, tag=None):
    """Run a one-slide document; the size and the centre of its picture, in cm."""
    import Scriptum

    (tmp_path / "data").mkdir()
    for name in ("curve_test.png", "world_avi.mp4"):
        shutil.copy(DATA_SOURCE / name, tmp_path / "data")
    template = pptx.Presentation(str(THIS_DIR / "template.pptx"))
    if tag:
        for layout in template.slide_layouts:
            for shape in layout.placeholders:
                if shape.has_text_frame and "<image:main_model/>" in shape.text:
                    shape.text_frame.text = tag
    template.save(str(tmp_path / "template.pptx"))
    (tmp_path / "case.yaml").write_text(HEAD + body, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    rdf = Scriptum.ReportDataFile("case.yaml")
    deck = Scriptum.ManagedPptx("template.pptx")
    deck.artist(rdf)
    deck.remove_slide(0)
    deck.save("out.pptx")

    (placed,) = [
        shape
        for slide in pptx.Presentation("out.pptx").slides
        for shape in slide.shapes
        if shape.shape_type in (MSO_SHAPE_TYPE.PICTURE, MSO_SHAPE_TYPE.MEDIA)
    ]
    centre = (
        (placed.left + placed.width / 2) / EMU_PER_CM,
        (placed.top + placed.height / 2) / EMU_PER_CM,
    )
    return size_cm(placed), centre


@pytest.mark.parametrize(
    "size, want",
    [
        ("", FITTED),
        (", width: 6cm", (6.0, 4.0)),  # one of the two keeps the proportions
        (", height: 3cm", (4.5, 3.0)),
        (", width: 6cm, height: 3cm", (6.0, 3.0)),  # both are taken as given
        (", width: 12cm", (12.0, 8.0)),  # larger than the box is allowed
        (", scale: 0.5", (4.58, 3.05)),  # of the size that fits the box
        (", scale: 1", FITTED),
        (", width: 6cm, scale: 0.5", (6.0, 4.0)),
    ],
)
def test_the_document_sets_the_size_in_the_box(size, want, tmp_path, monkeypatch):
    """The size asked for, and the middle of the box stays the middle."""
    found, centre = build(tmp_path, monkeypatch, PICTURE.format(size=size))

    assert found == pytest.approx(want, abs=0.011)
    assert centre == pytest.approx(BOX_CENTRE, abs=0.011)


def test_a_scale_beside_a_width_is_named(tmp_path, monkeypatch, capsys):
    build(tmp_path, monkeypatch, PICTURE.format(size=", width: 6cm, scale: 0.5"))

    assert "ignore scale= 0.50 since width or height is set" in capsys.readouterr().out


def test_a_scale_that_is_used_is_not_called_unidentified(tmp_path, monkeypatch, capsys):
    build(tmp_path, monkeypatch, PICTURE.format(size=", scale: 0.5"))

    assert "WARNING" not in capsys.readouterr().out


@pytest.mark.parametrize("written", ["50%", "0"])
def test_a_scale_that_cannot_be_used_is_named(written, tmp_path, monkeypatch, capsys):
    found, _ = build(tmp_path, monkeypatch, PICTURE.format(size=f", scale: {written}"))

    assert found == FITTED
    assert f"wants a number above 0, not '{written}'" in capsys.readouterr().out


def test_a_video_takes_its_size_the_same_way(tmp_path, monkeypatch):
    found, centre = build(tmp_path, monkeypatch, VIDEO.format(size=", width: 6cm"))

    assert found == (6.0, 4.0)
    assert centre == pytest.approx((12.61, 7.97), abs=0.011)


@pytest.mark.parametrize(
    "tag, size, want",
    [
        ("<image:main_model width=6cm/>", "", (6.0, 4.0)),
        ("<image:main_model scale=2/>", "", (18.32, 12.21)),
        # the document's size replaces the tag's, it is not mixed with it
        ("<image:main_model width=6cm/>", ", height: 3cm", (4.5, 3.0)),
        ("<image:main_model width=6cm/>", ", scale: 0.5", (4.58, 3.05)),
    ],
)
def test_the_tag_sets_the_size_unless_the_document_does(
    tag, size, want, tmp_path, monkeypatch
):
    found, centre = build(tmp_path, monkeypatch, PICTURE.format(size=size), tag=tag)

    assert found == pytest.approx(want, abs=0.011)
    assert centre == pytest.approx(BOX_CENTRE, abs=0.011)
