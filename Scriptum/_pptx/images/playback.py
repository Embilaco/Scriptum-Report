"""The Playback options of a PowerPoint movie, which python-pptx has no API for.

Everything the Playback panel offers lives in the slide's ``p:timing``, in the
``p:video``/``p:cMediaNode`` python-pptx already writes for every movie, or in
the ``p14:media`` extension of the picture itself:

====================== ==================================================
loop until stopped     ``p:cMediaNode/p:cTn/@repeatCount="indefinite"``
volume 0..100          ``p:cMediaNode/@vol``, the value times 1000
mute                   ``p:cMediaNode/@mute="1"``
hide while not playing ``p:cMediaNode/@showWhenStopped="0"``
full screen            ``p:video/@fullScrn="1"``
trim                   ``p14:media/p14:trim/@st`` and ``@end``, in ms
start automatically    a mediacall effect in the slide's main sequence
====================== ==================================================

Asked of PowerPoint itself on 2026-12-05, through a probe deck and COM: it
reads every one of these back as the Playback panel's own setting, and it
rewrites the timing tree byte for byte, so none of this is a shape PowerPoint
merely tolerates. Two answers from that session are built in here. ``@end`` is
the time trimmed *off the end*, not the end position -- ``st=1000 end=1000``
on a 30526 ms video gives PowerPoint StartPoint 1000, EndPoint 29526. And the
mediacall effect needs no duration: ``dur="indefinite"`` is reported as *after
previous* exactly like the real length in ms, which is why nothing here has to
know how long a video is.

"Start: Automatically" is the only one that is not an attribute. It is an
effect in the main sequence, which python-pptx never writes, so the sequence
is created when the slide has none -- as the XML literals below, which are
what PowerPoint writes for the same click in its own interface.
"""

from collections.abc import Mapping
from typing import Any

from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn

from ..template_utils import float_from_actions

#: the 2010 extension namespace, which python-pptx's nsmap does not carry
P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
P14_MEDIA = "{%s}media" % P14
P14_TRIM = "{%s}trim" % P14

#: the options that are on or off, as a tag argument or a modifier names them
FLAGS = ("loop", "autoplay", "mute", "hide", "fullscreen")

#: the options that carry a number: a percentage and two durations in seconds
NUMBERS = ("volume", "trimstart", "trimend")

#: how a document or a template may write them. The format itself refuses
#: `true` and `false` as values, so `yes`/`no` is the spelling that works
#: everywhere; a tag argument may also be bare -- <video:x loop/>.
YES = ("yes", "on", "true", "1")
NO = ("no", "off", "false", "0")

#: the main sequence a slide gets when it has none, as PowerPoint writes it
MAIN_SEQUENCE = (
    '<p:seq %s concurrent="1" nextAc="seek">'
    '<p:cTn id="%d" dur="indefinite" nodeType="mainSeq"><p:childTnLst/></p:cTn>'
    '<p:prevCondLst><p:cond evt="onPrev" delay="0">'
    "<p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>"
    '<p:nextCondLst><p:cond evt="onNext" delay="0">'
    "<p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>"
    "</p:seq>"
)

#: "Start: Automatically" -- the mediacall effect, with the ids to fill in:
#: the three nested cTn, the main sequence it waits for, the cmd's own cTn,
#: and the shape it plays
AUTOPLAY_EFFECT = (
    '<p:par %s><p:cTn id="%d" fill="hold">'
    '<p:stCondLst><p:cond delay="indefinite"/>'
    '<p:cond evt="onBegin" delay="0"><p:tn val="%d"/></p:cond></p:stCondLst>'
    '<p:childTnLst><p:par><p:cTn id="%d" fill="hold">'
    '<p:stCondLst><p:cond delay="0"/></p:stCondLst>'
    '<p:childTnLst><p:par><p:cTn id="%d" presetID="1" presetClass="mediacall"'
    ' presetSubtype="0" fill="hold" nodeType="afterEffect">'
    '<p:stCondLst><p:cond delay="0"/></p:stCondLst>'
    '<p:childTnLst><p:cmd type="call" cmd="playFrom(0.0)">'
    '<p:cBhvr><p:cTn id="%d" dur="indefinite" fill="hold"/>'
    '<p:tgtEl><p:spTgt spid="%d"/></p:tgtEl></p:cBhvr></p:cmd>'
    "</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>"
    "</p:childTnLst></p:cTn></p:par>"
)


def _said(written: Any, where: str) -> bool | None:
    """Read one yes-or-no answer, or name what cannot be read and ignore it."""
    text = str(written).strip().lower()
    if text in YES:
        return True
    if text in NO:
        return False
    print(
        f"WARNING: playback option {where} wants yes or no, not {written!r} -- ignored"
    )
    return None


def _number(written: Any, where: str) -> float | None:
    try:
        return float(str(written).strip())
    except (TypeError, ValueError):
        print(
            f"WARNING: playback option {where} wants a number, "
            f"not {written!r} -- ignored"
        )
        return None


def playbackFrom(tag: Any, actions: Mapping[str, Any]) -> dict:
    """What the template asks for, as the report document overrides it.

    The look belongs to the template, so the tag carries the defaults --
    ``<video:generic loop autoplay volume=30/>`` -- and a modifier on the fill
    overrides them for one video, ``no`` switching off what the tag turned on.
    Every option the two are silent about comes back False or None, which is
    what ``applyPlayback`` writes nothing for.
    """
    options = {}

    for name in FLAGS:
        state = None
        if tag is not None and name in tag.args:
            written = tag.args[name]
            # a bare argument is the flag itself: <video:generic loop/>
            state = (
                True
                if written is None
                else _said(written, f"{name}={written} on <{tag.puretag}/>")
            )
        if name in actions:
            # a modifier says what it says through `words()`, like every
            # other consumer of one -- `str()` is '' for the file-backed
            # kinds by design, so a flag read from a file went unheard
            said = _said(actions[name].words(), f"{name} of the video fill")
            if said is not None:
                state = said
        options[name] = bool(state)

    for name in NUMBERS:
        number = None
        if tag is not None and name in tag.args:
            number = _number(
                tag.args[name], f"{name}={tag.args[name]} on <{tag.puretag}/>"
            )
        if name in actions:
            told = float_from_actions(actions, name)
            if told is None:
                print(
                    f"WARNING: playback option {name} of the video fill "
                    f"wants a number -- ignored"
                )
            else:
                number = told
        options[name] = number

    return options


def _mediaNode(timing: Any, spid: int) -> Any | None:
    """The ``p:cMediaNode`` of the movie with that shape id."""
    if timing is None:
        return None
    for node in timing.iter(qn("p:cMediaNode")):
        target = node.find(qn("p:tgtEl") + "/" + qn("p:spTgt"))
        if target is not None and target.get("spid") == str(spid):
            return node
    return None


def _nextId(timing: Any) -> int:
    """One past the highest ``p:cTn`` id on the slide.

    The new nodes take ids from here instead of the slide being renumbered:
    a cTn id is referenced by ``p:tn/@val``, and a slide that already carries
    animations keeps every reference it has.
    """
    ids = [
        int(ctn.get("id"))
        for ctn in timing.iter(qn("p:cTn"))
        if (ctn.get("id") or "").isdigit()
    ]
    return max(ids, default=0) + 1


def _mainSequence(timing: Any) -> Any:
    """The slide's main sequence, created at the front when it has none."""
    root = timing.find(f"{qn('p:tnLst')}/{qn('p:par')}/{qn('p:cTn')}")
    children = root.find(qn("p:childTnLst"))
    for ctn in children.iter(qn("p:cTn")):
        if ctn.get("nodeType") == "mainSeq":
            return ctn
    sequence = parse_xml(MAIN_SEQUENCE % (nsdecls("p"), _nextId(timing)))
    # the sequence comes before the media nodes, as in PowerPoint's own files
    children.insert(0, sequence)
    return sequence.find(qn("p:cTn"))


def _addAutoplay(timing: Any, spid: int) -> None:
    main = _mainSequence(timing)
    first = _nextId(timing)
    effect = parse_xml(
        AUTOPLAY_EFFECT
        % (
            nsdecls("p"),
            first,
            int(main.get("id")),
            first + 1,
            first + 2,
            first + 3,
            spid,
        )
    )
    main.find(qn("p:childTnLst")).append(effect)


def applyPlayback(slide: Any, movie: Any, options: Mapping[str, Any]) -> None:
    """Write the options onto a movie ``add_movie`` has just placed."""
    if not any(options.values()):
        return

    timing = slide._element.find(qn("p:timing"))
    node = _mediaNode(timing, movie.shape_id)
    if node is None:
        print(
            "WARNING: the video has no media node in the slide timing, "
            "playback options are not applied"
        )
        return

    if options["loop"]:
        node.find(qn("p:cTn")).set("repeatCount", "indefinite")
    if options["mute"]:
        node.set("mute", "1")
    if options["hide"]:
        node.set("showWhenStopped", "0")
    if options["fullscreen"]:
        node.getparent().set("fullScrn", "1")  # the p:video around it

    volume = options["volume"]
    if volume is not None:
        if not 0 <= volume <= 100:
            print(
                f"WARNING: playback volume {volume:g} is not between 0 "
                f"and 100 -- taken as {min(max(volume, 0), 100):g}"
            )
            volume = min(max(volume, 0), 100)
        node.set("vol", str(int(round(volume * 1000))))

    start, end = options["trimstart"], options["trimend"]
    if start or end:
        media = movie._element.find(".//" + P14_MEDIA)
        if media is None:
            print(
                "WARNING: the video carries no p14:media extension, "
                "it cannot be trimmed"
            )
        else:
            trim = parse_xml(f'<p14:trim xmlns:p14="{P14}"/>')
            if start:
                trim.set("st", str(int(round(start * 1000))))
            if end:
                trim.set("end", str(int(round(end * 1000))))
            media.append(trim)

    if options["autoplay"]:
        _addAutoplay(timing, movie.shape_id)
