"""Tests for :mod:`rdf.values.image_value`, through a report document."""

from pathlib import Path

from _setup_values import *

from Scriptum.rdf.values import AnimationValue, ImageValue

# ``ImageValue`` depends on Pillow. Provide a light-weight stub when Pillow is not
# installed so the module can be imported in isolation.
try:  # pragma: no cover - optional dependency guard
    import PIL  # type: ignore
    import PIL.Image  # type: ignore  # noqa: F401
except ModuleNotFoundError:  # pragma: no cover - executed only when Pillow missing
    pil_module = types.ModuleType("PIL")
    pil_image_module = types.ModuleType("PIL.Image")
    pil_image_module.open = lambda filename: None  # type: ignore[assignment]
    pil_module.Image = pil_image_module  # type: ignore[attr-defined]
    sys.modules.setdefault("PIL", pil_module)
    sys.modules.setdefault("PIL.Image", pil_image_module)


# pytest fixture: injected by argument name -- each test that takes a
# 'workspace' parameter gets a fresh directory under pytest's per-test tmp_path.
@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    workdir = tmp_path / "workspace"
    workdir.mkdir()
    ensure_link(DATA_SOURCE, workdir / "data")
    return workdir


def _write_document(path: Path, image: str) -> Path:
    """A document whose one fill is ``image:preview``, loaded from ``data``."""
    path.write_text(
        "\n".join(
            [
                "_scriptum_:",
                "  version: 4",
                "  documenttype: docx",
                "  datadir: ./data",
                "_content_:",
                "  - section:figures:",
                f"      - image:preview: {{file: {image}}}",
            ]
        ),
        encoding="utf-8",
    )
    return path


def _image_task(rdf) -> object:
    return next(task for task in rdf.tasks if task.target == "image:preview")


def test_image_value_temperatures_dimensions(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """Existing images are loaded and expose their dimensions."""

    target_image = workspace / "data" / "camera.png"
    assert target_image.exists(), "sample image must be available for the test"

    class DummyImage:
        def __init__(self, size: tuple[int, int]):
            self.size = size

        # ImageValue opens the image in a `with` block, to close it at once
        def __enter__(self) -> "DummyImage":
            return self

        def __exit__(self, *exc) -> None:
            return None

    def fake_open(filename: str) -> DummyImage:
        assert Path(filename).name == target_image.name
        return DummyImage((640, 480))

    monkeypatch.chdir(workspace)
    monkeypatch.setattr(sys.modules["PIL.Image"], "open", fake_open)

    document = _write_document(workspace / "image.yaml", "camera.png")

    rdf = ReportDataFile(str(document))
    task = _image_task(rdf)
    assert task.value.type == "file" and task.value.subtype == "image"
    task.value.load()

    assert task.value.content.size == (640, 480)
    assert task.value.object.width == 640
    assert task.value.object.height == 480


def test_reading_an_image_leaves_its_file_free(workspace: Path) -> None:
    """Reading an image's size closes the file again.

    ``Image.open`` keeps the file open until the image is closed, and the
    value kept that open image: on Windows the file could then not be
    renamed, replaced or deleted while the report was being built (the
    handle went only when the program ended). Now the image is opened for
    its header and closed at once; its size, mode and format still answer.
    """
    pytest.importorskip("PIL.Image")
    import shutil

    source = workspace / "data" / "camera.png"
    image = workspace / "camera.png"
    shutil.copy(source, image)

    value = ImageValue(str(image), True)
    content = value.content

    assert content.size == (value.width, value.height)
    assert value.width > 0 and value.height > 0
    assert getattr(content, "fp", None) is None  # no handle kept, on any OS
    image.rename(workspace / "renamed.png")  # Windows: WinError 32 when open
    (workspace / "renamed.png").unlink()
    assert value.content is content  # read once, not opened again


def test_image_value_missing_file_returns_placeholder(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """Missing image files produce a descriptive placeholder string."""

    monkeypatch.chdir(workspace)
    document = _write_document(workspace / "image_missing.yaml", "not_available.png")

    rdf = ReportDataFile(str(document))
    task = _image_task(rdf)
    task.value.load()

    assert "no file with image" in task.value.content, (
        f"Asserion error: not found 'no file with image' in '{task.value.content}'"
    )
    assert not task.value.object.exists


def test_image_value_propagates_open_errors(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """Failures from ``Image.open`` bubble up for the caller to handle."""

    target_image = workspace / "data" / "camera.png"
    assert target_image.exists(), "sample image must be available for the test"

    def raising_open(filename: str) -> None:
        raise OSError("bad image")

    monkeypatch.chdir(workspace)
    monkeypatch.setattr(sys.modules["PIL.Image"], "open", raising_open)

    document = _write_document(workspace / "image_error.yaml", "camera.png")

    rdf = ReportDataFile(str(document))
    task = _image_task(rdf)

    with pytest.raises(OSError):
        task.value.load()


# ---------------------------------------------------------------------------
# AnimationValue: what to tell python-pptx a movie is.

#: a document whose one fill is a video, read from ``data``
VIDEO_DOCUMENT = """_scriptum_:
  version: 4
  documenttype: pptx
  datadir: ./data
_content_:
  - TitleContent:
      - video:clip: {file: world_avi.avi}
"""

#: extension -> content type, and the fall-back for anything unlisted
MIME_CASES = [
    ("clip.mp4", "video/mp4"),
    ("clip.m4v", "video/mp4"),
    ("clip.MOV", "video/quicktime"),
    ("clip.wmv", "video/x-ms-wmv"),
    ("clip.avi", "video/x-msvideo"),
    ("clip.mpg", "video/mpeg"),
    ("clip.mpeg", "video/mpeg"),
    ("clip.webm", "video/webm"),
    ("clip.mkv", "video/unknown"),
    ("clip", "video/unknown"),
    ("clip.mp4.bak", "video/unknown"),
    ("data/sub.dir/clip.mp4", "video/mp4"),
]


@pytest.mark.parametrize("filename, mime", MIME_CASES)
def test_animation_value_names_its_content_type(filename: str, mime: str) -> None:
    """The extension decides it, case does not, the unlisted stays unknown.

    A table of our own rather than ``mimetypes.guess_type``, which reads the
    Windows registry: the same video would be packed as ``video/avi`` on one
    machine and ``video/x-msvideo`` on the next, and the same document must
    render the same everywhere.
    """

    assert AnimationValue(filename, True).mime_type == mime


def test_only_a_video_names_a_content_type() -> None:
    """The property sits on the video, not on every file-backed image.

    An image part gets its type from python-pptx, which reads the image
    itself; moving this up to ``ImageValue`` would offer a .jpg a video type.
    """

    assert not hasattr(ImageValue("photo.jpg", True), "mime_type")


def test_the_video_a_document_builds_knows_its_type(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """The value a video fill carries is the one the back ends ask."""

    document = workspace / "video.yaml"
    document.write_text(VIDEO_DOCUMENT, encoding="utf-8")
    monkeypatch.chdir(workspace)

    rdf = ReportDataFile(str(document))
    task = next(task for task in rdf.tasks if task.target == "video:clip")

    assert task.value.object.mime_type == "video/x-msvideo"
