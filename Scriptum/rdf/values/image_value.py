#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

# covers some image AND video processing tools
# for now avoid using opencv2 or similar

import os


class ImageValue:
    """from task to content used in elements etc."""

    def __init__(self, filename: str, exists: bool):
        self.subtype = "image"
        self.filename = filename
        self.exists = exists
        self.width = -1
        self.height = -1
        self._parsed = None

    @property
    def content(self):
        if self.exists:
            if not self._parsed:
                # imported here, not at module level: parsing an .rdf that
                # places no images must not require Pillow, so that rdf stays
                # usable on its own.
                from PIL import Image

                # Opened for its header only and closed at once: Image.open
                # keeps the file open until the image is closed, and on
                # Windows an open handle blocks renaming, replacing or
                # deleting the file while the report is built. Nothing reads
                # the pixels -- the back ends place a picture by its file
                # name -- so the closed image still answers size, mode and
                # format, which is all that is asked of it.
                with Image.open(self.filename) as opened:
                    pass
                self._parsed = content = opened
            else:
                content = self._parsed
            self.width, self.height = content.size

            return content
        else:
            return str(self)

    def __str__(self) -> str:
        if self.exists:
            return f"image from file: {self.filename!r}"
        else:
            return f"no file with image: {self.filename!r}"

    def __repr__(self) -> str:
        return f"{self.filename!r} exists: {self.exists} ({self.subtype})"


#: What python-pptx has to be told a movie is: it writes 'video/unknown'
#: into [Content_Types].xml when nobody says. A table of our own rather than
#: mimetypes.guess_type, which on Windows reads the registry -- the same
#: document must pack the same file the same way on every machine.
VIDEO_MIME = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".mov": "video/quicktime",
    ".wmv": "video/x-ms-wmv",
    ".avi": "video/x-msvideo",
    ".mpg": "video/mpeg",
    ".mpeg": "video/mpeg",
    ".webm": "video/webm",
}


class AnimationValue(ImageValue):
    def __init__(self, filename: str, exists: bool):
        super().__init__(filename, exists)
        self.subtype = "video"

    @property
    def content(self):
        if self.exists:
            # video wont be opened to avoid dependency on cv2-module or others
            # we do use the poster image later instead!
            content = self.filename
            self.width, self.height = (-1, -1)

            return content
        else:
            return str(self)

    @property
    def mime_type(self) -> str:
        """the content type the movie part is stored with, from the extension

        Both PowerPoint video paths ask this one object, so a deck cannot end
        up with two answers for the same file, and rdf needs no back end to
        know it. An extension nobody listed stays 'video/unknown', which is
        what python-pptx would have written anyway.
        """
        return VIDEO_MIME.get(
            os.path.splitext(self.filename)[1].lower(), "video/unknown"
        )

    def __str__(self) -> str:
        if self.exists:
            return f"video from file: {self.filename!r}"
        else:
            return f"no file with video: {self.filename!r}"
