"""A video is stored in the deck with its real content type.

python-pptx takes the type of a movie part from its ``mime_type`` argument
and defaults to ``video/unknown``, which is what both video paths used to
leave in ``[Content_Types].xml``.  PowerPoint plays such a part anyway, as
it sniffs the bytes, but the package says what it packed everywhere else,
and a player that trusts the manifest -- a browser, a viewer, a converter --
has nothing to go on.  The type now comes from the file extension through
``AnimationValue.mime_type``, so both call sites read the same answer.
"""

from pathlib import Path
import shutil
import sys
import zipfile

import pytest

pptx = pytest.importorskip('pptx')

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
      - video:general: {{file: {video}, image:poster: {{file: world_avi_poster.jpg}}}}
"""

#: the video as a template added at a marker -- the copyAndFill path
AT_A_MARKER = """  - TitleContent:
      - title: A video
      - marker:content:
          - video:generic: {{file: {video}, image:poster: {{file: world_avi_poster.jpg}}}}
"""

PATHS = [(ON_THE_SLIDE, 'the slide placeholder'), (AT_A_MARKER, 'a marker')]

#: the two videos the fixtures carry, and what the manifest must call them
VIDEOS = [('world_avi.mp4', 'video/mp4'),
          ('world_avi.avi', 'video/x-msvideo')]


def content_types(tmp_path, monkeypatch, body):
    """Run one single-slide document and read the deck's own manifest."""
    import Scriptum

    shutil.copy(THIS_DIR / 'template.pptx', tmp_path)
    (tmp_path / 'data').mkdir()
    for name in ('world_avi.mp4', 'world_avi.avi', 'world_avi_poster.jpg'):
        shutil.copy(DATA_SOURCE / name, tmp_path / 'data')
    (tmp_path / 'case.yaml').write_text(HEAD + body, encoding='utf-8')
    monkeypatch.chdir(tmp_path)

    rdf = Scriptum.ReportDataFile('case.yaml')
    deck = Scriptum.ManagedPptx('template.pptx')
    deck.artist(rdf)
    deck.remove_slide(0)
    deck.save('out.pptx')

    with zipfile.ZipFile('out.pptx') as deck_file:
        return deck_file.read('[Content_Types].xml').decode('utf-8')


@pytest.mark.parametrize('video, mime', VIDEOS)
@pytest.mark.parametrize('where, how', PATHS)
def test_the_movie_part_carries_its_own_type(video, mime, where, how,
                                             tmp_path, monkeypatch):
    """Through either path, the extension decides what the manifest says."""
    manifest = content_types(tmp_path, monkeypatch, where.format(video=video))

    assert mime in manifest, f'{video} from {how}: {manifest}'
    assert 'video/unknown' not in manifest, f'{video} from {how}: {manifest}'
