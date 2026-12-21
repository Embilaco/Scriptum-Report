"""Image element helpers for PowerPoint rendering."""

from collections.abc import Mapping, Sequence
from typing import Any

from ...rdf import ReportTask
from ...rdf.values import ImageValue
from ...tag import Tag
from ..base import PptElement
from ..units import units
from .playback import applyPlayback, playbackFrom


class PptImageElement(PptElement):
    """Image and video handling for PowerPoint shapes."""

    def __init__(self, elem: Any, tags: Sequence[Tag]):
        super().__init__(elem)
        self.tags = tags
        self.type = "image"

    # the next two functions are a legacy but work
    # next step could a unification with the "template"-module(class) copyAndFill method
    def fillImage(self, tag: Tag, task: ReportTask) -> None:
        value = task.value
        if value.type == "file" and value.object.exists:
            tag.args["shape"] = True

            width, height, top, left = getSizeFrom(
                tag=tag, image=value.object, shape=self, units=units
            )
            slide = self.thing._parent._parent
            slide.shapes.add_picture(
                value.object.filename, top=top, left=left, width=width, height=height
            )
            delete_shape(self.thing)
        else:
            self.leaveAMissingNote(tag, str(value.object))

    def fillAnimation(self, tag: Tag, task: ReportTask) -> None:
        value = task.value
        value.load()
        actions = task.actions
        if value.type == "file" and value.object.exists:
            posterimage = actions.get("image:poster") or actions.get("image")
            problem = posterProblem(posterimage)
            if problem:
                # python-pptx places a movie behind a poster frame, so there
                # is nothing to place without one -- say so and carry on
                print(
                    f"ERROR: video {value.object.filename!r} at "
                    f"{tag.puretag} {problem} -- not placed"
                )
                self.leaveAMissingNote(
                    tag, f"video {value.object.filename!r} {problem}"
                )
                return
            assert posterimage is not None  # posterProblem said it is usable

            tag.args["shape"] = True

            width, height, top, left = getSizeFrom(
                tag=tag, image=posterimage.object, shape=self, units=units
            )
            slide = self.thing._parent._parent
            movie = slide.shapes.add_movie(
                movie_file=value.content,
                mime_type=value.object.mime_type,
                poster_frame_image=posterimage.object.filename,
                top=top,
                left=left,
                width=width,
                height=height,
            )
            applyPlayback(slide, movie, playbackFrom(tag, actions))
            delete_shape(self.thing)
        else:
            self.leaveAMissingNote(tag, str(value.object))

    def leaveAMissingNote(self, tag: Tag, note: str) -> None:
        shape = self.thing
        shape.text = note
        tag.burn()


def posterProblem(posterimage: Any | None) -> str | None:
    """Why a video's poster image cannot be used, or None when it can.

    python-pptx needs a poster frame for every movie, so a video without a
    usable one cannot be placed at all -- the poster is mandatory
    (docs/rdf.md, *Videos*).  The answer is the end of a sentence, so that
    both video paths name the same reason at the tag and leave the same
    note in the shape.
    """
    if posterimage is None:
        return "has no poster image (image:poster)"
    poster = getattr(posterimage, "object", None)
    if not getattr(poster, "exists", False):
        name = getattr(poster, "filename", poster)
        return f"names a poster image {name!r} that does not exist"
    return None


def getSizeFrom(
    tag: Tag,
    image: ImageValue,
    shape: PptImageElement | None,
    units: Mapping[str, Any],
) -> tuple[float, float, float, float]:
    """Extract the size from tag, shape or/and image if possible."""

    top = 0
    left = 0

    width = tag.getLength("width", units)
    height = tag.getLength("height", units)
    scale = tag.getFloat("scale")
    useshape = "shape" in tag.args
    # read only when useshape is true, which is only so after they were set below
    shapew = shapeh = shapet = shapel = 0

    if scale and (width or height):
        print(
            f"Image: {image!r} - ignore scale={scale:5.2f} since width or height is set"
        )
        scale = None

    if useshape and (width or height):
        print(
            f"Image: {image!r} - ignore shape size since since width or height is set"
        )
        shape = None
        useshape = False
    elif not useshape:
        shape = None
        useshape = False
    elif shape:
        thing = shape.thing
        shapew, shapeh = thing.width, thing.height
        shapet, shapel = thing.top, thing.left
    else:
        useshape = False

    # reading `content` opens the image (Pillow) and sets its width/height
    _ = image.content
    imagew, imageh = image.width, image.height
    imagew = units["pt"](imagew)
    imageh = units["pt"](imageh)
    ratio = imagew / imageh

    if scale:
        imagew = scale * imagew
        imageh = scale * imageh

    if useshape:
        top = shapet
        left = shapel
        sratio = shapew / shapeh
        if sratio > ratio:
            nshapew = shapew / sratio * ratio
            left += 0.5 * (shapew - nshapew)
            shapew = nshapew
        elif sratio < ratio:
            nshapeh = shapeh * sratio / ratio
            top += 0.5 * (shapeh - nshapeh)
            shapeh = nshapeh

    if not width and not height:
        if useshape:
            width = shapew
            height = shapeh
        else:
            width = imagew
            height = imageh
    elif width and not height:
        height = width / ratio
    elif height and not width:
        width = height * ratio

    # the branches above leave neither width nor height None
    return width, height, top, left  # pyright: ignore[reportReturnType]


def delete_shape(shape: Any) -> None:
    """Remove the XML element for a shape."""

    shape_element = shape._element
    if shape_element.getparent() is not None:
        shape_element.getparent().remove(shape_element)
        shape_element._element = None
