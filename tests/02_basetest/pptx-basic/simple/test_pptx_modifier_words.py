"""A caption on a slide says its words, wherever they come from.

``description`` on a picture, a video or a table and the child tags of a
text template are modifiers that carry words (docs/rdf.md, *What a modifier
carries*). The clones wrote ``str()`` of the modifier, which is ``''`` for a
file-backed value, so ``description: {file: caption.txt}`` and
``description: {parfile: model.nv, parameter: Solver}`` left ``Fig:`` with
nothing behind it and nothing in the log. A table went further: its caption
is worked out by the table value, which knew a literal and ``{from: row1}``
only, and for anything else -- a file, a parameter, a date, an empty
string -- handed the clone ``None`` to write, which raised ``TypeError``.
"""

from pathlib import Path
import shutil
import sys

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
  - TitleContent:
      - title: Captions
      - marker:content:
"""

#: a modifier as the document writes it, and the words it carries
WORDS = [
    ('a literal', 'a literal'),
    ('{file: caption.txt}', 'words from a file'),
    ('{parfile: model.nv, parameter: Solver}', 'Abaqus 2026'),
    ('{parfile: model.nv, parameter: NPoints}', '12474'),
    ("{date: 2022-12-15, format: '%Y-%m-%d'}", '2022-12-15'),
]


def build(tmp_path, monkeypatch, entry):
    import Scriptum

    shutil.copy(THIS_DIR / 'template.pptx', tmp_path)
    (tmp_path / 'data').mkdir()
    for name in ('screw.png', 'world_avi.mp4', 'world_avi_poster.jpg'):
        shutil.copy(DATA_SOURCE / name, tmp_path / 'data')
    (tmp_path / 'data' / 'caption.txt').write_text('words from a file',
                                                   encoding='utf-8')
    (tmp_path / 'data' / 'model.nv').write_text(
        'Solver:Abaqus 2026\nNPoints:12474\n', encoding='utf-8')
    (tmp_path / 'data' / 'small.csv').write_text('A;B\n1;2\n', encoding='utf-8')
    (tmp_path / 'case.yaml').write_text(HEAD + f'          - {entry}\n',
                                        encoding='utf-8')
    monkeypatch.chdir(tmp_path)

    rdf = Scriptum.ReportDataFile('case.yaml')
    deck = Scriptum.ManagedPptx('template.pptx')
    deck.artist(rdf)
    deck.remove_slide(0)
    deck.save('out.pptx')
    return [shape.text_frame.text.strip()
            for slide in pptx.Presentation('out.pptx').slides
            for shape in slide.shapes if shape.has_text_frame]


@pytest.mark.parametrize('written, words', WORDS)
def test_a_picture_caption_says_its_words(written, words, tmp_path, monkeypatch):
    texts = build(tmp_path, monkeypatch,
                  f'image:generic: {{file: screw.png, description: {written}}}')

    assert f'Fig: {words}' in texts, texts


@pytest.mark.parametrize('written, words', WORDS)
def test_a_video_caption_says_its_words(written, words, tmp_path, monkeypatch):
    texts = build(tmp_path, monkeypatch,
                  'video:generic: {file: world_avi.mp4, '
                  'image:poster: {file: world_avi_poster.jpg}, '
                  f'description: {written}}}')

    assert f'Video: {words}' in texts, texts


@pytest.mark.parametrize('written, words', WORDS + [('{from: row1}', 'A')])
def test_a_table_caption_says_its_words(written, words, tmp_path, monkeypatch):
    texts = build(tmp_path, monkeypatch,
                  f'table:default: {{file: small.csv, description: {written}}}')

    assert f'Table: {words}' in texts, texts


def test_an_empty_table_caption_is_empty_and_no_more(tmp_path, monkeypatch):
    """``description: ''`` is a caption with nothing in it, not an error."""
    texts = build(tmp_path, monkeypatch,
                  "table:default: {file: small.csv, description: ''}")

    assert 'Table:' in texts, texts


@pytest.mark.parametrize('written, words', WORDS)
def test_a_text_template_child_says_its_words(written, words,
                                              tmp_path, monkeypatch):
    texts = build(tmp_path, monkeypatch,
                  f'text:insert: {{text: main, info: {written}, more: m}}')

    assert f'Some further info {words}' in texts, texts


def test_a_missing_caption_file_is_named_on_the_slide(tmp_path, monkeypatch):
    """A caption that cannot be read says so where it would have stood, as a
    fill does -- an empty ``Fig:`` hides the mistake."""
    texts = build(tmp_path, monkeypatch,
                  'image:generic: {file: screw.png, '
                  'description: {parfile: not-there.nv, parameter: Solver}}')

    assert any(text.startswith('Fig: ') and 'not-there.nv' in text
               and 'not found' in text for text in texts), texts
