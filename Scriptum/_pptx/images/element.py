"""Image element helpers for PowerPoint rendering."""

from collections.abc import Mapping, Sequence
from typing import Any

from ...rdf import ReportTask
from ...rdf.values import ImageValue
from ...tag import Tag
from ..base import PptElement
from ..template_utils import float_from_actions, length_from_actions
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
            width, height, top, left = getSizeFrom(
                tag=tag,
                image=value.object,
                actions=task.actions,
                shape=self,
                units=units,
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

            width, height, top, left = getSizeFrom(
                tag=tag,
                image=posterimage.object,
                actions=actions,
                shape=self,
                units=units,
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
    actions: Mapping[str, Any],
    shape: PptImageElement,
    units: Mapping[str, Any],
) -> tuple[int, int, int, int]:
    """Width, height, top and left of a picture that takes the place of *shape*.

    Without a size asked for, the picture is as large as fits the shape. A
    ``width`` or ``height`` is taken as given, also where it is larger than
    the shape: one of the two keeps the picture's proportions, both together
    are the size, as in Word. ``scale`` is of the size that fits. The middle
    of the picture is the middle of the shape in every case.

    The document's size replaces the tag's as a whole, so a height in the
    document is not combined with a width in the tag.
    """
    width = length_from_actions(actions, "width")
    height = length_from_actions(actions, "height")
    scale = float_from_actions(actions, "scale")
    if "scale" in actions and (scale is None or scale <= 0):
        print(
            f"WARNING: scale of {image.filename!r} wants a number above 0, "
            f"not {actions['scale'].words()!r} -- ignored"
        )
        scale = None
    if not (width or height or scale):
        width = tag.getLength("width", units)
        height = tag.getLength("height", units)
        scale = tag.getFloat("scale")

    if scale and (width or height):
        print(
            f"Image: {image!r} - ignore scale={scale:5.2f} since width or height is set"
        )
        scale = None

    # reading `content` opens the image (Pillow) and sets its width/height
    _ = image.content
    ratio = image.width / image.height

    box = shape.thing
    if width and height:
        pass
    elif width:
        height = width / ratio
    elif height:
        width = height * ratio
    else:
        width = min(box.width, box.height * ratio)
        height = width / ratio
        if scale:
            width *= scale
            height *= scale

    top = box.top + 0.5 * (box.height - height)
    left = box.left + 0.5 * (box.width - width)
    return round(width), round(height), round(top), round(left)


def delete_shape(shape: Any) -> None:
    """Remove the XML element for a shape."""

    shape_element = shape._element
    if shape_element.getparent() is not None:
        shape_element.getparent().remove(shape_element)
        shape_element._element = None
