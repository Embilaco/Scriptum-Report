# Scriptum - A Python Report Generator

by Thomas Emmel, temmel007@gmail.com

## Preface

this document is "work in progress"
 - Such a package is always *not* perfect
 - Documentation grows with its usage and its users
 - conclusion: feedback is required

## Content

 1. Overview
 2. The templates
 3. The report documents
 4. Run and finish
 5. Looking at the structure — `structure()`

### Where to read on

New to Scriptum? Read in this order:

 1. this page, sections 1 to 4: the idea, the templates, the report document, a run;
 2. the worked examples in the source tree, `tests/04_examples` (`wordreport`, `pptreport`, `essay`): a template, a YAML document and a notebook each, ready to run and change;
 3. [tags.md](./tags.md): how tags are written in a template;
 4. [rdf.md](./rdf.md): the report document, *The whole format on one screen* and *General rules* first, the rest as a reference;
 5. [tools.md](./tools.md): the checkers to run on a template or a document before a build.

Section 5 of this page and the background on removing a Word section (2.1) help when a result is not what you expected; skip them on a first read.


## 1. Overview

First of all, and to be crystal clear, this package is not meant for creation of single documents, but to simplify when you have to create all kind of reports over and over again, while keeping some kind of basic layout and formatting, changing only the content!

Scriptum is not build from scratch, it works only with the python packages python-docx and python-pptx written by many and authored by [Steve Canny](https://github.com/scanny), see sources on GitHub:
 - python-pptx: https://github.com/scanny/python-pptx, https://python-pptx.readthedocs.io/en/latest/
 - python-docx: https://github.com/python-openxml/python-docx, https://python-docx.readthedocs.io/en/latest/

Both packages facilitate the XML-syntax given by Microsoft (https://docs.microsoft.com/en-us/dotnet/api/microsoft.office.core) for these document formats, thus they are quite open and flexible, even if not everything is obvious and simple.

It is - as long as documents are created, opened or changed - independent from the underlying system. Thus it runs on any OS as long as the Python packages are available. However, certain things in Microsoft documents require the tools themselves, for instance a TableOfContents object cannot be updated from Python, it requires a running Word (c). Thus the final touch requires the tools themselves; it uses the win32com.client API from the optional `pywin32` package (`pip install Scriptum-Report[windows]`), and there has been no testing of how to do this in the context of Office 365.

Scriptum tries to mimic the LaTeX principles to separate content and mark-up. It further takes the concept of a "style" represented by a template and transfers everything, repeatable and automatable to Microsoft Office.

## 2. The templates

A Scriptum "template" is PPTX- or a DOCX-file that contains some fixed content, for instance a company logo, headers, footers and variable content in a most flexible way, "master slides", "sections" and so on. It may contain some colors and even more, although the package currently relies mostly on the styles used by Microsoft and contains lot of room for further improvements.

Microsoft Office files are themselves based on a XML-Spec (https://en.wikipedia.org/wiki/Office_Open_XML), which is used in the background in python-docx and python-pptx. Scriptum adds another layer of "pseudo XML-like syntax" to it by structuring the documents, the slides and sections into pieces following a strict XML definition. However, neither Word, nor PowerPoint are quite usable XML-editors and thus some derivations from the [XML specs](https://www.w3.org/TR/xml/) was necessary:
 - XML tags can be defined as usual, using a open `<tag>` + close `</tag>` syntax, or a self-closed `<tag/>` syntax
 - Tags are **case insensitive** and some restrictions are required due to limitations in the Microsoft Office documents, the exact definition is described in [tags.md](./tags.md)
 - A wrong tagging in the context of a wrong XML syntax will either be detected by Scriptum or it causes an error during execution. Thus, it is always wise to test and check before running productive.

### 2.1 Word templates

Word can structure documents in so-called "sections" (Layout -> Breaks -> Section Breaks) which are used in the templates and "connected" to the XML `<section:name>`+`</section:name>`. A Word template needs no particular section. `<section:template>` is where blueprints that belong to no section of its own live — everything that can be added at a `<marker:foo/>` — and typesetting removes it at the end of the run; a template without one builds normally and says so once, since a blueprint flagged `template` anywhere in the content works just as well. The content sections may be named anything and there may be any number of them, `<section:title>` being a convention of the shipped templates rather than a rule. Any tag between a closing section and the next opening is ignored. All text in that space between may appear or not in the final document.

The `<section:template>` contains several templates for tables, figures and paragraphs that can be reused at most locations in the document. The `<section:title>` contains - no wonder - the title and things in that context like a table of contents if required. 

Every other `<section:xxx>` stays where it is and as it is.

Nesting elements like `<subsection:...>` can be reused inside the parent element as long as there is a `template` argument in the nesting element. It will be just handled as a template and reused when requested. Every element the report document addresses needs such a blueprint of its own, standing under the parent the document names it under and carrying a name that is unique in the document: an address is positional, so a `<sub3section:step>` that sits under `<subsection:alpha>` cannot be addressed under `<subsection:beta>` — that entry is dropped with a warning. Content that exists in no section at all can only be placed through a `<marker:foo/>`, from a blueprint in the `<section:template>` at the end of the template.

A `breakbefore` argument puts a page break in front of the element, before every instance of it **except the first** — that one starts where the blueprint stands and needs no break to get there. A block flagged this way and used once therefore gets no page break; put one in the template itself, in front of the blueprint, if the first is to start on a fresh page as well.

A `<marker:foo/>` tag is used to place the content into different nested levels. 

Headers and Footers contains only simple self-closing tags. At least complex open/closed tags were not tested intensively.

#### Removing a section: why its headers and footers do not wander

*Background for template authors; skip it on a first read.* Typesetting removes `<section:template>`, and that section always stands at the end of the template. Removing the *last* section of a Word document is where Word itself misbehaves, and the reason is where Word keeps a section's settings.

Every section has a settings block, `w:sectPr`, with its headers and footers (default, first page, even pages), its page size, orientation, margins and columns. Word stores that block at the **end** of the section, not at its start: in the paragraph mark of the section break that closes it. The last section has no break after it, so its block stands at the very end of the body, and a document always has that last block. With three sections the XML reads:

```
<w:p> BODY-1 … <w:pPr><w:sectPr> H1, F1, page 1 </w:sectPr></w:pPr></w:p>   section break 1
<w:p> BODY-2 … <w:pPr><w:sectPr> H2, F2, page 2 </w:sectPr></w:pPr></w:p>   section break 2
<w:p> BODY-3 … </w:p>
<w:sectPr> H3, F3, page 3 </w:sectPr>                                        end of the body
```

A block describes the text **above** it, up to the break before. So removing a section is removing its text together with the block below it:

- **The first section or one in the middle:** its last paragraph carries its block and goes with the text. The other sections keep their blocks, and nothing changes for them.
- **The last section:** its block is the body's last one and cannot go. Emptying the section leaves break 2 in place, followed by an empty section that still has H3, F3 and an extra page. Removing break 2 as well, which is what Word does when you select the end of a document from a section break and delete it, puts BODY-2 directly above the body's last block: **section 2 now shows the deleted section's header and footer** (H3, F3) and takes its page setup. This is the "the deleted header overwrites the one before" effect, and it is no Word bug, only the rule that the settings stand at the end.

Tested in Word 16 with three sections whose headers and footers differ (H1/F1, H2/F2, H3/F3); the second line of each cell is what the remaining sections show:

| removed | Word, deleting from the break to the end | Scriptum up to 3.0.0 | the previous header copied into the removed section first | Scriptum now |
|---|---|---|---|---|
| section 1 | H2, H3 | H2, H3 | H2, H3 | H2, H3 |
| section 2 | H1, H3 | H1, H3 | H1, H3 | H1, H3 |
| section 3 | H1, **H3** | H1, **H1** | H1, **H1** | H1, H2 |

Scriptum used to do what Word does and then set "link to previous" on the deleted section's block, which gave section 2 the header of section 1. Copying the previous header into the section about to go, an earlier idea, does not help either: the link set afterwards overrides it, it misses the first-page and even-page headers and the page setup, and a header copied as XML loses its pictures, whose references belong to the header part they came from.

**What Scriptum does now** when it removes the last section: it removes its text, then takes the block of break 2 out of its paragraph and puts it at the end of the body in place of the removed section's block. It is the same block, moved, so section 2 keeps every header and footer it had and its page setup. The paragraph that carried break 2 (the one with `</section:...>`) is no longer a break once the block has left it, so no extra section or break remains. If text stands beside the closing tag, the paragraph stays as an ordinary one and keeps it. If it held only the tag, which the clean-up has blanked by then, it is removed, so the document does not end in an empty line or a blank page. Clean-up never removes a section's last paragraph itself, because normally that paragraph carries the break. The header and footer parts only the removed section used are dropped from the file, so the template section's header text does not ride along unseen in the finished document.

**One case no strategy fixes, and Scriptum does not meet it:** a header set to *link to previous* has no content of its own and shows the header of the section before it. If section 3 is linked and section 2 is removed, section 3 now shows section 1's header. Scriptum only ever removes the last section, so it does not arise; a template that relies on a linked header should link it to a section that stays.

### 2.2 Powerpoint templates

PowerPoint uses so-called "layouts" (View -> Slide Master) to define new type of slides and layouts. Scriptum just takes these layouts and place them as new slides into the final presentation. `<tag>` + `</tag>` is usually an exception since most elements can be addressed directly with a self-closed `<tag/>`.

A `<marker:foo/>` tag is used to place more content usually on the free area of the slide.

The size of the content depends on the final requirements and it is simple to mess up a slide.

A text that comes from a file (a `file:` text, a `parfile:` value, a source code listing) is fitted into its box the way PowerPoint's own "resize shape to fit text" does; see *Fitting a text into its box* in [rdf.md](./rdf.md).

Any other text is not changed. PowerPoint does not shrink a text that is too long for its box when the file is opened (it does so only once the text is edited), so Scriptum checks every filled text placeholder and text box when the presentation is built and prints a `WARNING: text at 'tag' overflows its box: written at 10.5 pt, fits at 9 pt or less` for one that does not fit. It warns and changes nothing. A one-line field drawn lower than its line counts as fitting while the line fits its width; the largest size in a text is the one measured; a text whose size neither it nor its layout placeholder states is not checked. Measuring needs the font file, which is found on Windows and macOS; elsewhere (WSL, CI) the check is skipped with one `NOTE` per presentation.

A colour is written in the report document beside the text it paints, `{text: Draft, color: B00020}`, or read from a parameter file; see *Values* in [rdf.md](./rdf.md). Everything else about the look (fonts, sizes, fills, borders) comes from the template.

## 3. The report documents

The report data file is a YAML document (`.yaml`) that connects content with the layout. It is the fuel for the driver Scriptum, how to add and place the content into the templates: its structure nests the way the template nests, every entry names a tag of the template as its address, and the value is what goes there.

The tags described before are the "addresses" the document writes against.

This is a huge chapter for itself and thus details can be found in [rdf.md](./rdf.md). (Earlier versions read a hand-written line format with the extension `.rdf`; it is gone, and `ReportDataFile` reads `.yaml` only.)

## 4. Run and finish

(prereq: change to the folder where the files below are located and Scriptum is in your environment, see the Install section of the README)

Finally, this is quite simple as:


```python
import Scriptum
rdf = Scriptum.ReportDataFile('report_word.yaml')
mydoc = Scriptum.ManagedDocx('template.docx')
mydoc.typesetting(rdf)
mydoc.save('result_word.docx',finish=True, createpdf=True)
```

    setting the letters:
     ...
    done
    

or 

```python
import Scriptum
rdf = Scriptum.ReportDataFile('report_ppt.yaml')
myppt = Scriptum.ManagedPptx('template.pptx')
myppt.artist(rdf)
myppt.save('result_powerpoint.pptx',finish=True, createpdf=True)
```

    painting the shapes:
     ...
    done
    


The arguments `finish=True` and `createpdf=True` take effect on Windows only, with an installed Word or PowerPoint respectively: the finished file is re-saved by the Office application itself and, with `createpdf=True`, exported as a PDF beside it. Elsewhere they are ignored with a message.

Only Word can build a table of contents, since only Word knows the page numbers. So `typesetting` empties every table of contents of a Word document (and every list of tables and figures) down to one line, *Update this field (F9) to build the table.*, and leaves the field itself for Word to fill: `finish=True` does that, as does F9 in Word. For a document that is not finished here, `mydoc.save('result_word.docx', updatefields=True)` has Word offer to update the fields when the file is opened; Word asks until it has saved the file once. `typesetting(rdf, emptytoc=False)` keeps the entries the template had.

## 5. Looking at the structure — `structure()`

When a document does not come out as expected, the question is usually *what
did it think I meant?* — which blocks it decided to create, how many of each,
and where it put them. `ManagedDocx.structure()` answers it: it runs only the
step that creates and places the instances, and then leaves everything else
alone.

```python
import Scriptum
rdf = Scriptum.ReportDataFile('report_word.yaml')
mydoc = Scriptum.ManagedDocx('template.docx')
mydoc.structure(rdf)
mydoc.save('structure.docx')
```

Open `structure.docx` in Word and you see the tags, not a report:

```
<subsection:content id=1>...
<subsection:content id=2>...
<subsection:content template>...
```

- each **clone carries the instance number** the document addresses it by,
  `id=1`, `id=2`, and so on — a tag without one is instance 1;
- a **blueprint that was not used is still there**, still carrying
  `template`, so you can see which ones went unused and inside which parent;
- every **marker entry is already placed**, in front of the
  `<marker:foo/>` it belongs to;
- **nothing is filled**, so every fill tag is still readable as the address
  it is;
- and the run still reports an address it could not place, which is what
  most often sent you looking in the first place.

The file is a diagnostic, not a report: no tag is cleaned, no blueprint is
pruned, the `<section:template>` stays and the document properties are not
set. Word only — a PowerPoint slide is created while the content is filled,
so there is no structure to look at before it.

