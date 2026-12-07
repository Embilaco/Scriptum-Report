"""The Playback options of a video, from the template's tag and the document.

python-pptx places a movie and stops there: every option PowerPoint's Playback
panel offers lives in the slide's ``p:timing`` or in the picture's ``p14:media``
extension, and nothing wrote them.  ``Scriptum._pptx.images.playback`` does,
for both video paths, and these tests read the XML back out of the saved deck
-- the same XML PowerPoint was asked about on 2026-12-05 with a probe deck and
COM, where it reported each one as the panel's own setting and rewrote the
timing tree byte for byte.

The look belongs to the template, so the tag carries the defaults and a
modifier on the fill overrides them for one video.  ``yes``/``no`` rather than
``true``/``false``: the format refuses those two words as values (docs/rdf.md,
*Scalars*), and a tag argument may be bare as well -- ``<video:general loop/>``.
"""

from pathlib import Path
import shutil
import sys

import pytest

pptx = pytest.importorskip('pptx')
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

THIS_DIR = Path(__file__).resolve().parent
CASE_ROOT = THIS_DIR.parent
if str(CASE_ROOT) not in sys.path:
    sys.path.append(str(CASE_ROOT))

from _setup_pptx_basic import *          # noqa: F401,F403

from Scriptum._pptx.images.playback import P14_MEDIA, P14_TRIM

HEAD = """_scriptum_:
  version: 4
  documenttype: pptx
  datadir: ./data
_content_:
"""

POSTER = 'image:poster: {file: world_avi_poster.jpg}'

#: the video in the slide's own placeholder -- the fillAnimation path
ON_THE_SLIDE = ('  - ResultsAnimation:\n'
                '      - title: A video\n'
                '      - video:general: {file: world_avi.mp4, ' + POSTER + '%s}\n')

#: the video as a template added at a marker -- the copyAndFill path
AT_A_MARKER = ('  - TitleContent:\n'
               '      - title: A video\n'
               '      - marker:content:\n'
               '          - video:generic: {file: world_avi.mp4, ' + POSTER + '%s}\n')

#: both paths, and the tag each one is addressed by
PATHS = [(ON_THE_SLIDE, 'video:general'), (AT_A_MARKER, 'video:generic')]


def walk(shapes):
    for shape in shapes:
        yield shape
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from walk(shape.shapes)


def retag(deck_path, puretag, arguments):
    """Write *arguments* onto a tag of the template, as an author would."""
    deck = pptx.Presentation(deck_path)
    found = 0
    for master in deck.slide_masters:
        for layout in master.slide_layouts:
            for shape in walk(layout.shapes):
                if not shape.has_text_frame:
                    continue
                paragraph = shape.text_frame.paragraphs[0]
                if paragraph.text.strip() == f'<{puretag}/>':
                    paragraph.runs[0].text = f'<{puretag} {arguments}/>'
                    found += 1
    assert found == 1, f'{puretag} stands {found} times in the template'
    deck.save(deck_path)


def build(tmp_path, monkeypatch, body, tag=None, arguments=None):
    """Run a one-slide document and give back the slide holding the movie."""
    import Scriptum

    shutil.copy(THIS_DIR / 'template.pptx', tmp_path)
    if arguments:
        retag(tmp_path / 'template.pptx', tag, arguments)
    (tmp_path / 'data').mkdir(exist_ok=True)
    for name in ('world_avi.mp4', 'world_avi_poster.jpg'):
        shutil.copy(DATA_SOURCE / name, tmp_path / 'data')
    (tmp_path / 'case.yaml').write_text(HEAD + body, encoding='utf-8')
    monkeypatch.chdir(tmp_path)

    rdf = Scriptum.ReportDataFile('case.yaml')
    deck = Scriptum.ManagedPptx('template.pptx')
    deck.artist(rdf)
    deck.remove_slide(0)
    deck.save('out.pptx')

    out = pptx.Presentation('out.pptx')
    for slide in out.slides:
        movies = [shape for shape in slide.shapes
                  if shape.shape_type == MSO_SHAPE_TYPE.MEDIA]
        if movies:
            return slide, movies[0]
    raise AssertionError('no movie in the deck')


def media_node(slide):
    timing = slide._element.find(qn('p:timing'))
    nodes = list(timing.iter(qn('p:cMediaNode')))
    assert len(nodes) == 1, f'{len(nodes)} media nodes'
    return nodes[0]


def main_sequence(slide):
    timing = slide._element.find(qn('p:timing'))
    return [ctn for ctn in timing.iter(qn('p:cTn'))
            if ctn.get('nodeType') == 'mainSeq']


def ctn_ids(slide):
    timing = slide._element.find(qn('p:timing'))
    return [ctn.get('id') for ctn in timing.iter(qn('p:cTn'))]


@pytest.mark.parametrize('where, tag', PATHS)
def test_a_video_nobody_set_up_is_left_alone(where, tag, tmp_path, monkeypatch):
    """Nothing asked, nothing written -- the deck is as python-pptx made it."""
    slide, movie = build(tmp_path, monkeypatch, where % '')

    node = media_node(slide)
    assert node.get('mute') is None
    assert node.get('showWhenStopped') is None
    assert node.find(qn('p:cTn')).get('repeatCount') is None
    assert node.getparent().get('fullScrn') is None
    assert movie._element.find('.//' + P14_TRIM) is None
    assert not main_sequence(slide)


@pytest.mark.parametrize('where, tag', PATHS)
def test_the_media_node_options_are_written(where, tag, tmp_path, monkeypatch):
    """loop, mute, hide and volume all sit on the media node."""
    slide, movie = build(tmp_path, monkeypatch,
                         where % ', loop: yes, mute: yes, hide: yes, volume: 30')

    node = media_node(slide)
    assert node.find(qn('p:cTn')).get('repeatCount') == 'indefinite'
    assert node.get('mute') == '1'
    assert node.get('showWhenStopped') == '0'
    assert node.get('vol') == '30000', 'the percentage times 1000'


@pytest.mark.parametrize('where, tag', PATHS)
def test_full_screen_sits_on_the_video_node(where, tag, tmp_path, monkeypatch):
    """One level up from the others: p:video, not p:cMediaNode."""
    slide, movie = build(tmp_path, monkeypatch, where % ', fullscreen: yes')

    assert media_node(slide).getparent().get('fullScrn') == '1'


@pytest.mark.parametrize('where, tag', PATHS)
def test_trim_cuts_seconds_off_each_end(where, tag, tmp_path, monkeypatch):
    """Seconds in the document, milliseconds in the XML.

    ``end`` is the time trimmed off the end, not the end position -- which is
    what PowerPoint answered for ``st=1000 end=1000`` on a 30526 ms video:
    StartPoint 1000, EndPoint 29526.
    """
    slide, movie = build(tmp_path, monkeypatch,
                         where % ', trimstart: 1.5, trimend: 2')

    trim = movie._element.find('.//' + P14_TRIM)
    assert trim is not None, 'no p14:trim under the picture'
    assert (trim.get('st'), trim.get('end')) == ('1500', '2000')
    assert trim.getparent().tag == P14_MEDIA


@pytest.mark.parametrize('where, tag', PATHS)
def test_autoplay_adds_the_mediacall_effect(where, tag, tmp_path, monkeypatch):
    """A main sequence is created, with a playFrom call on the movie."""
    slide, movie = build(tmp_path, monkeypatch, where % ', autoplay: yes')

    sequence = main_sequence(slide)
    assert len(sequence) == 1, 'exactly one main sequence'

    commands = list(slide._element.iter(qn('p:cmd')))
    assert len(commands) == 1
    assert commands[0].get('cmd') == 'playFrom(0.0)'
    target = commands[0].find(f"{qn('p:cBhvr')}/{qn('p:tgtEl')}/{qn('p:spTgt')}")
    assert target.get('spid') == str(movie.shape_id), 'it plays this movie'

    waits = [tn.get('val') for tn in slide._element.iter(qn('p:tn'))]
    assert waits == [sequence[0].get('id')], 'the effect waits for the sequence'

    ids = ctn_ids(slide)
    assert len(set(ids)) == len(ids), f'cTn ids must be unique per slide: {ids}'


@pytest.mark.parametrize('where, tag', PATHS)
def test_the_template_tag_carries_the_options(where, tag, tmp_path, monkeypatch):
    """The look belongs to the template: a bare flag and an argument on it."""
    slide, movie = build(tmp_path, monkeypatch, where % '',
                         tag=tag, arguments='loop volume=30')

    node = media_node(slide)
    assert node.find(qn('p:cTn')).get('repeatCount') == 'indefinite'
    assert node.get('vol') == '30000'


@pytest.mark.parametrize('where, tag', PATHS)
def test_the_document_overrides_the_tag(where, tag, tmp_path, monkeypatch):
    """``no`` switches off what the template turned on, per video."""
    slide, movie = build(tmp_path, monkeypatch,
                         where % ', loop: no, volume: 80',
                         tag=tag, arguments='loop volume=30')

    node = media_node(slide)
    assert node.find(qn('p:cTn')).get('repeatCount') is None
    assert node.get('vol') == '80000'


@pytest.mark.parametrize('said', ['yes', 'on', '1'])
def test_every_spelling_of_yes(said, tmp_path, monkeypatch):
    slide, movie = build(tmp_path, monkeypatch, ON_THE_SLIDE % f', loop: {said}')

    assert media_node(slide).find(qn('p:cTn')).get('repeatCount') == 'indefinite'


@pytest.mark.parametrize('said', ['no', 'off', '0'])
def test_every_spelling_of_no(said, tmp_path, monkeypatch):
    slide, movie = build(tmp_path, monkeypatch, ON_THE_SLIDE % f', loop: {said}',
                         tag='video:general', arguments='loop')

    assert media_node(slide).find(qn('p:cTn')).get('repeatCount') is None


def test_a_value_that_is_neither_is_named_and_ignored(tmp_path, monkeypatch,
                                                      capsys):
    """A document that says something else is told, and the run goes on."""
    slide, movie = build(tmp_path, monkeypatch, ON_THE_SLIDE % ', loop: maybe')
    printed = capsys.readouterr().out

    assert media_node(slide).find(qn('p:cTn')).get('repeatCount') is None
    assert "wants yes or no, not 'maybe' -- ignored" in printed, printed


def test_a_volume_out_of_range_is_named_and_clamped(tmp_path, monkeypatch,
                                                    capsys):
    slide, movie = build(tmp_path, monkeypatch, ON_THE_SLIDE % ', volume: 300')
    printed = capsys.readouterr().out

    assert media_node(slide).get('vol') == '100000'
    assert 'not between 0 and 100' in printed, printed


def test_a_flag_can_come_from_a_file(tmp_path, monkeypatch):
    """A modifier says what it says through ``words()``, file-backed or not.

    ``str()`` of a file-backed value is ``''`` by design -- the words are
    what ``words()`` answers -- so a flag written this way used to arrive as
    neither yes nor no and be ignored with a warning.
    """
    (tmp_path / 'data').mkdir(exist_ok=True)
    (tmp_path / 'data' / 'loop.txt').write_text('yes\n', encoding='utf-8')

    slide, movie = build(tmp_path, monkeypatch,
                         ON_THE_SLIDE % ', loop: {file: loop.txt}')

    assert media_node(slide).find(qn('p:cTn')).get('repeatCount') == 'indefinite'


def test_a_number_can_come_from_a_file(tmp_path, monkeypatch):
    """The numbers read their modifier the way the flags do.

    ``float_from_actions`` asked the value object for a scalar of its own and
    then tried ``float()`` of it -- neither of which a file-backed value
    answers, having no ``value`` and no ``__float__`` -- so a volume written
    this way was named in a WARNING and ignored.
    """
    (tmp_path / 'data').mkdir(exist_ok=True)
    (tmp_path / 'data' / 'volume.txt').write_text('30\n', encoding='utf-8')

    slide, movie = build(tmp_path, monkeypatch,
                         ON_THE_SLIDE % ', volume: {file: volume.txt}')

    assert media_node(slide).get('vol') == '30000'


def test_a_number_can_come_from_a_parameter_file(tmp_path, monkeypatch):
    """A report whose figures come out of a parameter file brings this one too.

    The reader types what it reads, so ``Volume:40`` arrives as an int and
    ``words()`` is what says it.
    """
    (tmp_path / 'data').mkdir(exist_ok=True)
    (tmp_path / 'data' / 'run.nv').write_text('Volume:40\n', encoding='utf-8')

    slide, movie = build(
        tmp_path, monkeypatch,
        ON_THE_SLIDE % ', volume: {parfile: run.nv, parameter: Volume}')

    assert media_node(slide).get('vol') == '40000'


def test_a_trim_can_come_from_a_file(tmp_path, monkeypatch):
    """Seconds in the file, milliseconds in the XML, as a written trim is."""
    (tmp_path / 'data').mkdir(exist_ok=True)
    (tmp_path / 'data' / 'trim.txt').write_text('1.5\n', encoding='utf-8')

    slide, movie = build(tmp_path, monkeypatch,
                         ON_THE_SLIDE % ', trimstart: {file: trim.txt}')

    trim = movie._element.find('.//' + P14_TRIM)
    assert trim is not None, 'no p14:trim under the picture'
    assert trim.get('st') == '1500'


def test_a_number_from_a_file_that_is_not_there_is_named_and_ignored(
        tmp_path, monkeypatch, capsys):
    """A missing file says so, and saying so is not a number.

    What stands afterwards is python-pptx's own ``vol="80000"``: it writes
    that into every media node it makes (``pptx/oxml/slide.py``), so an
    unasked volume is not absent here but 80 percent -- which is what the
    Playback panel shows for a movie placed by anything.
    """
    slide, movie = build(tmp_path, monkeypatch,
                         ON_THE_SLIDE % ', volume: {file: gone.txt}')
    printed = capsys.readouterr().out

    assert media_node(slide).get('vol') == '80000', "python-pptx's own default"
    assert 'volume of the video fill wants a number' in printed, printed
