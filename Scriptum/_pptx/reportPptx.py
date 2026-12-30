#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
##################
# MODULE _pptx.reportPptx
# PROVIDES
#   class ManagedPptx - manage a full powerpoint pptx-file and combines all other
#   modules in the package
#                       main entry for powerpoint-documents


#
import os

from pptx import Presentation

from ..element.fit import fitOf, use
from ..rdf.tasks.report_task import GLOBAL_ROOT, ReportTask
from ..tag.tag import getTag, puretagOf
from ..version import version
from .attrs import getColorFromSolidFill
from .base import extractFontAndDecorators, genericFill
from .items import NAMESPACE, collectItems, fillItems, linkItems
from .paragraphs.fitting import FITTED
from .shapes import getShapes
from .slide import Slide
from .templates import makeTemplate
from .textfit import FitCheck


class ManagedPptx:
    """manage the template given by a presentation
    first step: extract everything
    second step: use these values (tbd)
    """

    def __init__(self, document_name, debug=False):
        """open the presentations and initialize several things"""
        self.document_name = document_name
        self._debug = debug

        if debug:
            print("Loading presentation template...")
        self.document = Presentation(document_name)

        # first of all we scan all layouts for syntactical errors
        # and
        # sort them

        # to be filled:
        self.layouts = {}  # this will hold all layouts that can be used for new slides
        # this will hold all layouts named "config:foo" that contain configs for colors,
        # sizes etc.
        self.config_layouts = {}
        # this will hold all layouts named "template:bar" that contain structures to be
        # used elsewhere
        self.template_layouts = {}

        # first of all scan it

        errors = self.extractLayouts()
        self.errors = errors
        self.warnings = []

        if errors:
            print("\n".join(errors))
            print("every further error may be a result of these errors...")

        # most of the following is experimental

        self.extractConfig()

        self.extractTemplates()

        if debug:
            if errors:
                print("... loaded with errors!")
            else:
                print("... successfully loaded!")

        # store the template in action
        # yes, that is dangerous in case we are working with more than one template in
        # the same session
        self.slides = []  # we ignore all existing slides!
        self.collectglobal = []
        self.allelements = {}
        self.items = {}  # what the section slides list, see items.py
        self.itemsWritten = set()  # the item names of the current slide
        self.itemLinks = []  # (shape, layout, name, number) to link, see items.py
        self.itemSlides = {}  # (layout, name, number) -> the slide of that item

    # ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    def extractLayouts(self) -> list:
        """extract all layouts in a presentation for further usage
        extract "Config:XXX" layouts as well

        check shapes and tags during that loop, but do not store them

        limitation: we do extract only the first master, every other master will be
        ignored
        """

        errors = []

        for layout in self.document.slide_layouts:
            lname = layout.name.lower().replace(" ", "").strip()

            # we assume that there is no layouts with the same normalizd name!
            if (
                lname in self.config_layouts
                or lname in self.layouts
                or lname in self.template_layouts
            ):
                errors += [
                    "found multiple layouts that return the normalized name "
                    f"{lname!r}, laout is {layout.name!r}"
                ]

            if lname.startswith("documentation"):
                # ignore documentation - those layouts will never be used
                continue

            elif lname.startswith("config:"):
                self.config_layouts[lname.replace("config:", "")] = layout

                # scan all shapes for errors
                allshapes = getShapes(layout, placeholder=False)
                for shape in allshapes:
                    # tags must be opened and closed in the same shape
                    _open = []
                    for tag in shape.tags:
                        if tag.tagtype == "open":
                            _open += [tag.puretag]
                        elif (
                            tag.tagtype == "close"
                            and _open
                            and tag.puretag == _open[-1]
                        ):
                            _open = _open[:-1]
                    if _open:
                        errors += [
                            "xml element(s) are not fully closed in layout "
                            f"{layout.name!r}"
                        ]
                        errors += [f"   {o!r} unclosed" for o in _open]

            elif lname.startswith("template:"):
                # layouts which contain layouts
                self.template_layouts[lname.replace("template:", "")] = layout

                # scan all shapes for errors
                allshapes = getShapes(layout, placeholder=False)
                for shape in allshapes:
                    # tags must be opened and closed in the same shape
                    _open = []
                    for tag in shape.tags:
                        if tag.tagtype == "open":
                            _open += [tag.puretag]
                        elif (
                            tag.tagtype == "close"
                            and _open
                            and tag.puretag == _open[-1]
                        ):
                            _open = _open[:-1]
                    if _open:
                        errors += [
                            "xml element(s) are not fully closed in layout "
                            f"{layout.name!r}"
                        ]
                        errors += [f"   {o!r} unclosed" for o in _open]
            else:
                # normal pptx layout slides
                self.layouts[lname] = layout

                # scan all shapes for errors
                allshapes = getShapes(layout, placeholder=True)
                for element in allshapes:
                    for tag in element.tags:
                        if tag.tagtype != "simple":
                            errors += [
                                f"Expect simple tag in {tag.rawtag} for layout "
                                f"{layout.name!r}"
                            ]

        return errors

    # ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    def extractConfig(self, verbose=False):
        """used to extract some defaults and settings defined in the template"""
        self.config = {}

        # extract colors
        # There is a single table on that layout to store all known colors
        # each cell contains a different color
        colors = {}
        for layoutname in self.config_layouts:
            if not layoutname.lower().startswith("colors"):
                continue
            layout = self.config_layouts[layoutname]
            for shape in layout.shapes:
                if hasattr(shape, "has_table") and shape.has_table:
                    for r in shape.table.rows:
                        for cell in r.cells:
                            if cell.text:
                                colorname = cell.text.lower()
                                solidFill = cell._tc.tcPr.solidFill
                                colors[colorname] = getColorFromSolidFill(solidFill)
        self.config["colors"] = colors

        # extract fonts and sizes
        #    <p type=xxx/> - for normal paragraphs, captions, headers
        #    <p type=code/> - for code font, just font spec, size will be derived by
        #    paragraph
        #    <p type=.../> - custom font for special words
        #    <size:tiny/>, <size:small/>, ... - just the font sizes, follow latex or a
        #    different notation

        pars = {}
        sizes = {}
        for layoutname in self.config_layouts:
            if not layoutname.lower().startswith("defaults"):
                continue
            layout = self.config_layouts[layoutname]
            for shape in layout.shapes:
                if not hasattr(shape, "text"):
                    continue
                tags = getTag(shape.text)
                if tags:
                    # extract only first tag
                    tag = tags[0]
                    if tag.ns == "p" and tag.name == "p" and "type" in tag.args:
                        pars[tag.args["type"]] = extractFontAndDecorators(
                            shape.text_frame.paragraphs[0]
                        )
                    elif tag.ns == "size":
                        sizes[tag.name] = int(
                            extractFontAndDecorators(shape.text_frame.paragraphs[0])[
                                "sz"
                            ]
                        )  # /100

        self.config["paragraphs"] = pars
        self.config["sizes"] = sizes

    # ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    def extractTemplates(self, verbose=False) -> None:
        """extract templates which are

        tables with a <table:foo/> tag in the first cell
        groupshapes with a picture and at least a text-shape with a <image:foo/> tag
        shapes with text and a structure or a simpe tag or series of simple tags
        groupshapes with text and ...
        shapes with the same name:ns tags like table:default and
        table:default:description
        """
        self.templates = {}
        for layout in self.template_layouts.values():
            candidates = {}
            for shape in layout.shapes:
                shapes = getShapes(shape)

                if len(shapes) > 1:
                    # this is a groupshape, use it as it is, there is no combination
                    # method implemented yet
                    self.templates.update(makeTemplate(shapes, ttype="group"))
                    continue

                if not shapes or not shapes[0].tags:
                    continue

                # otherwise those are single shapes with single tags
                tag = shapes[0].tags[0]
                candidates[(tag.name, tag.ns)] = candidates.get(
                    (tag.name, tag.ns), []
                ) + [shapes[0]]
            for key, candidate in candidates.items():
                self.templates.update(makeTemplate(candidate, ttype=key[1]))

    # ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    def add_slide(self, layoutname: str) -> Slide:
        """add a slide given by layoutname"""

        lname = layoutname.lower().replace(" ", "").strip()
        layout = self.layouts[lname]
        self.currentslide = Slide(self.document, layout)
        self.slides += [self.currentslide]

        return self.currentslide

    # ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    def remove_slide(self, index: int) -> None:
        """remove a slide given by index"""

        xml_slides = self.document.slides._sldIdLst
        slides = list(xml_slides)
        xml_slides.remove(slides[index])

    # ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    def applyTask(self, task: ReportTask):
        """use a task from reportData-classes and apply the content to the document"""

        value = task.value
        section = task.path[0]
        target = task.target

        if section == GLOBAL_ROOT:
            # find globally all elements with that tag
            # collect them all to complete them at the end of everything
            self.collectglobal += [(target, task)]

        elif task.what == "copy":
            # every time we go back to highest level we create a new slide
            # thus every task after this one works on self.currentslide!
            slide = self.add_slide(section)
            # a section slide shows the items of all its kind, its own one
            # highlighted: written here, the fills below leave them alone
            places, lists = self.items.get(task.serial, ({}, {}))
            self.itemsWritten = set(lists)
            for shape, name, number in fillItems(slide, places, lists):
                self.itemLinks.append((shape, section, name, number))
            for name, number in places.items():
                self.itemSlides[(section, name, number)] = slide.slide

            # however we need to collect all elements to do the global tasks later, just
            # before saving
            for element in slide.ph:
                for tag in element.tags:
                    self.allelements[tag.puretag] = self.allelements.get(
                        tag.puretag, []
                    ) + [element]

        elif task.what == "add":
            # adding content which does not yet exist requires templates
            # to be added where a @marker:content exists as general shape and target
            # we need to find the task.where first
            # task.where is the marker's canonical four-slot address;
            # tag_in_ph is keyed by puretag, as the layout spells it.
            mpath = [puretagOf(task.where)]
            elems = self.findElements(path=mpath)
            if not elems:
                print(
                    f"CHECK: ups, no way to add, there is no task {mpath[-1]} in path "
                    f"{'.'.join(mpath[:-1])}"
                )
            else:
                if len(elems) > 1:
                    # this should usually not happen - but who knows
                    print(
                        "WARNING: found more than one element as base shape for 'add' "
                        "operation!"
                    )
                    print(f"         will take the first only on {mpath!r}")
                elem = elems[0]
                if target in self.templates:
                    tmpl = self.templates[target]
                    tmpl.copyAndFill(
                        self.currentslide.slide, elem.thing, value, task.actions
                    )

                else:
                    print(f"WARNING: ups, there is no template {target} in templates")

        elif value.type == "information only":
            pass  # is never used - just for infomation and debugging added
        else:
            # those are the simple tasks where we simply replace the content/tag
            namespace, _, name = target.partition(":")
            if namespace == NAMESPACE and name.split(":")[0] in self.itemsWritten:
                return
            elems = self.findElements(path=[target])
            if elems:
                genericFill(elems, task)

    # ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    def findElements(self, inall=None, path=None, start=None, alternative=None):
        """implement different ways to find elements/shapes"""
        elems = []
        if inall is not None:
            elems += self.allelements.get(inall, [])
        elif path and start is None:
            slide = self.currentslide
            if len(path) > 1:
                print(
                    "WARNING: confusing path used to address placeholder: "
                    f"{'.'.join(path)}"
                )
                print("         take last section of that path!")
            p = path[-1]  # should be one element in all cases
            elems = slide.tag_in_ph.get(p, [])
        return elems

    # ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    def artist(
        self, rdf, directfill=True, globalfill=True, cleardust=True, setproperties=True
    ):
        """the final marriage between document and rdf"""
        print("painting the shapes:")
        # how a text from a file is fitted into its box: the document's
        # `fit:` setting, the rest by default for slides
        use(fitOf(getattr(rdf.settings, "fit", None), "pptx"), "pptx")
        FITTED.clear()
        if not directfill:
            print("   SKIP: fill the canvas...")
        else:
            print("   fill the canvas...")
            self.items = collectItems(rdf.tasks, self.layouts)
            for task in rdf.tasks:
                self.applyTask(task)
            # every slide is there now, the later ones included
            linkItems(self.itemLinks, self.itemSlides)

        if not globalfill:
            print("   SKIP: fill the global canvas...")
        else:
            print("   fill the global canvas...")
            if self.collectglobal:
                # do now the global tasks
                for where, task in self.collectglobal:
                    elems = self.findElements(inall=where)
                    if elems:
                        genericFill(elems, task)

        # before the dust is cleared: an unfilled placeholder still holds its
        # tag then, which is how the check tells it from a filled one
        print("   check that the texts fit...")
        FitCheck().checkAll(self.filledTexts())

        if not cleardust:
            print("   SKIP: clearing all the dust...")
        else:
            print("   clearing all the dust...")
            # hide all placeholders with a blank
            for elems in self.allelements.values():
                for elem in elems:
                    if (
                        elem.thing.has_text_frame
                        and elem.isplaceholder
                        and not elem.thing.text
                    ):
                        elem.thing.text = " "

        if not setproperties:
            print("   SKIP: set properties...")
        else:
            print("   set properties...")

            documenttitle = rdf.settings.documenttitle
            self.document.core_properties.author = f"Scriptum {version}"
            self.document.core_properties.title = documenttitle

        print("done")

    def filledTexts(self):
        """(shape, tag) of every text placeholder and placed text box"""
        for puretag, elems in self.allelements.items():
            for elem in elems:
                if elem.type == "text":
                    yield elem.thing, puretag
        for template in self.templates.values():
            yield from getattr(template, "placed", [])

    # ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    def save(self, filename, finish=False, createpdf=False):
        """do a final cleanup and save the result"""

        # save from with python-pptx
        self.document.save(filename)

        if finish:
            if os.name != "nt":
                print(f"Running on {os.name} will prevent any finishing work...")
            else:
                # win32com is imported at finish time, not at module import:
                # a Windows install without pywin32 keeps a working back end,
                # and only the one step that needs Office reports the gap.
                try:
                    import win32com.client
                except ImportError:
                    print(
                        "finishing needs pywin32 -- the Scriptum-Report[windows] "
                        "extra; the presentation is saved, but unfinished"
                    )
                    return

                in_file = os.path.abspath(filename)
                out_file = os.path.abspath(
                    os.path.splitext(os.path.basename(filename))[0] + ".pdf"
                )
                ppSaveAsPDF = 32

                try:
                    try:
                        powerp = win32com.client.GetActiveObject(
                            "PowerPoint.Application"
                        )
                        doquit = False
                    except Exception:  # noqa: BLE001 - PowerPoint over COM (pywin32): com_error and friends; finish must not fail
                        powerp = win32com.client.Dispatch("PowerPoint.Application")
                        doquit = True
                    # PowerPoint refuses Visible = False on the application
                    # (and with UserControl = True it cannot be hidden at
                    # all), so the deck is opened without a window instead:
                    # nothing appears on the desktop, and a PowerPoint the
                    # user already has open keeps its own windows untouched.
                    ppt = powerp.Presentations.Open(in_file, WithWindow=False)
                    # PowerPoint's Close() takes no SaveChanges argument (Word's
                    # Document.Close does), and Save() alone no-ops on a deck
                    # opened unmodified: mark it dirty so PowerPoint really
                    # rewrites the file, then close plainly.
                    ppt.Saved = False
                    ppt.Save()
                    if createpdf:
                        ppt.SaveAs(out_file, FileFormat=ppSaveAsPDF)
                    ppt.Close()
                    if doquit:
                        powerp.Quit()
                except Exception as e:  # noqa: BLE001 - PowerPoint over COM (pywin32): com_error and friends; finish must not fail
                    print(f"failed to update and save as PDF\nReason:\n{e}")
