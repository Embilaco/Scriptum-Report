"""A video whose poster image cannot be used is reported, not fatal.

python-pptx places a movie behind a poster frame, so a video fill needs the
``image:poster`` modifier docs/rdf.md calls mandatory.  Without it the fill
died on ``AttributeError: 'NoneType' object has no attribute 'object'``, and
with a poster file that is not there on Pillow's ``FileNotFoundError`` --
nothing around the fill catches either, so one such video ended the whole
run.  Both video paths -- the slide's own placeholder (``fillAnimation``) and
a template added at a marker (``AnimationTemplate.copyAndFill``) -- now name
the video, the tag and the reason in one ERROR line, leave that text where
the video would have stood, and carry on.
"""

from pathlib import Path
import re
import shutil
import sys

import pytest

pptx = pytest.importorskip('pptx')
from pptx.enum.shapes import MSO_SHAPE_TYPE

THIS_DIR = Path(__file__).resolve().parent
CASE_ROOT = THIS_DIR.parent
if str(CASE_ROOT) not in sys.path:
    sys.path.append(str(CASE_ROOT))

from _setup_pptx_basic import *          # noqa: F401,F403

HEAD = """_scriptum_:
  version: 4
  documenttype: pptx
  datadir: ./data
_content_:
"""

#: the video in the slide's own placeholder -- the fillAnimation path
ON_THE_SLIDE = """  - ResultsAnimation:
      - title: A video
      - video:general: {{file: world_avi.mp4{poster}}}
"""

#: the video as a template added at a marker -- the copyAndFill path
AT_A_MARKER = """  - TitleContent:
      - title: A video
      - marker:content:
          - video:generic: {{file: world_avi.mp4{poster}}}
"""

NO_POSTER = ''
POSTER_GONE = ', image:poster: {file: not-there.jpg}'
POSTER_THERE = ', image:poster: {file: world_avi_poster.jpg}'


def build(tmp_path, monkeypatch, body):
    """Run one single-slide document and read the deck back."""
    import Scriptum

    shutil.copy(THIS_DIR / 'template.pptx', tmp_path)
    (tmp_path / 'data').mkdir()
    for name in ('world_avi.mp4', 'world_avi_poster.jpg'):
        shutil.copy(DATA_SOURCE / name, tmp_path / 'data')
    (tmp_path / 'case.yaml').write_text(HEAD + body, encoding='utf-8')
    monkeypatch.chdir(tmp_path)

    rdf = Scriptum.ReportDataFile('case.yaml')
    deck = Scriptum.ManagedPptx('template.pptx')
    deck.artist(rdf)
    deck.remove_slide(0)
    deck.save('out.pptx')

    shapes = [shape for slide in pptx.Presentation('out.pptx').slides
              for shape in slide.shapes]
    texts = [shape.text_frame.text.strip()
             for shape in shapes if shape.has_text_frame]
    movies = [shape for shape in shapes
              if shape.shape_type == MSO_SHAPE_TYPE.MEDIA]
    return texts, movies


@pytest.mark.parametrize('where, tag', [(ON_THE_SLIDE, 'video:general'),
                                        (AT_A_MARKER, 'video:generic')])
def test_a_video_without_a_poster_is_reported(where, tag, tmp_path,
                                              monkeypatch, capsys):
    """No ``image:poster`` at all: the run finishes, the slide says why."""
    texts, movies = build(tmp_path, monkeypatch,
                          where.format(poster=NO_POSTER))
    printed = capsys.readouterr().out

    assert not movies, 'the video was placed although it has no poster'
    assert any('world_avi.mp4' in text and 'no poster image' in text
               for text in texts), texts
    # the video is named as the document reaches it, datadir and all
    assert re.search(rf"ERROR: video '.*world_avi\.mp4' at {tag} has no"
                     r" poster image \(image:poster\) -- not placed",
                     printed), printed


@pytest.mark.parametrize('where, tag', [(ON_THE_SLIDE, 'video:general'),
                                        (AT_A_MARKER, 'video:generic')])
def test_a_video_whose_poster_file_is_gone_is_reported(where, tag, tmp_path,
                                                       monkeypatch, capsys):
    """A poster named but not there: the file is named, as a fill does."""
    texts, movies = build(tmp_path, monkeypatch,
                          where.format(poster=POSTER_GONE))
    printed = capsys.readouterr().out

    assert not movies, 'the video was placed although its poster is gone'
    assert any('world_avi.mp4' in text and 'not-there.jpg' in text
               for text in texts), texts
    assert re.search(rf"ERROR: video '.*world_avi\.mp4' at {tag} names a"
                     r" poster image '.*not-there\.jpg' that does not exist"
                     r" -- not placed", printed), printed


@pytest.mark.parametrize('where', [ON_THE_SLIDE, AT_A_MARKER])
def test_a_video_with_its_poster_is_placed_and_silent(where, tmp_path,
                                                      monkeypatch, capsys):
    """The working case is untouched: the movie is in the deck, nothing said."""
    texts, movies = build(tmp_path, monkeypatch,
                          where.format(poster=POSTER_THERE))
    printed = capsys.readouterr().out

    assert len(movies) == 1, [s.shape_type for s in movies]
    assert 'poster' not in printed, printed
    assert not any('no poster image' in text for text in texts), texts
