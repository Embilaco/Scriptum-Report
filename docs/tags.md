# About tags and tag formats
A tag is a string like this

`<this:tag argument1 argument2>`

which is an opening tag that requires a closing tag:

`</this:tag>`

This

`<simple:tag/>`

is a simple tag since it closes itself

## Quotes

Quotes "" or '' are not used inside tags which is against [XML specs](https://www.w3.org/TR/xml/). However, Word is mangling this text and the quotes here are Unicode characters different to Python quotes. Thus, in contrast to XML specs it is
`<image:generic width=9cm>` instead of `<image:generic width="9cm">`.
Nevertheless, this template follows XML-syntax as far as possible.

## Span

It is *not* possible to have tags span multiple paragraphs! Thus `<` cannot be in one paragraph while the closing `/>` is in the next paragraph.

Tags are not case sensitive: `<a/>` is the same as `<A/>`

## Regex

This is the current regular expression used to find the tags:

`'[a-z]+[a-z0-9_\- :;,=]*'`

which means: we always ever start with a letter. This might evolve, but some limits should kept in mind:

## Namespaces

A tag is this:
`namespace:name` or `name` only, both have to start with a letter and cannot include and non-ascii letters, but may include numbers.
Arguments after a ` ` blank cannot include colons `:` or blanks themselves; the blank divides different arguments. An argument can carry a value with `=`, as in `width=9cm`.

## Other characters

 * Comma `,` or semicolon `;` are useful only in `<comment: bla, bla, bla/>` which is an ignored tag
 * The equal character `=` gives an argument a value. Four kinds are read: `style=` on a text tag holding source code, a Pygments style name; `width=` and `height=` on an image — a number with a unit, `mm`, `cm`, `in`/`inch` or `pt`, as in `width=9cm`, and anything else is ignored — `volume=`, `trimstart=` and `trimend=` on a video, plain numbers (*Playback arguments* below), and `id=` below. Sizes and offsets can also come from the report document as *modifiers* (`width`, `height`, `top`, `left`, `bottom`, `right` — see [rdf.md](./rdf.md)); those are written in the document, never in the tag.

## Special arguments:

 - `id=N` — the **instance number**. A tag without it is instance 1, which is what lets a pristine template be read without editing it; when a block is cloned, only the *opening* tag of the clone is numbered (`<subsection:foo id=2>`), never the closing one, exactly as XML puts attributes on the opening tag. Numbering rather than renaming is what keeps a `_global_` fill — which matches on the plain `namespace:name` — reaching every clone.

 - `template` (not used in Powerpoint)

The `template` argument flags a block as a *blueprint*: every instance the report document writes is a clone, the first included, and each further instance is placed directly behind the one before it — so whatever the template holds between two blocks stays behind all of them. **A block can only be repeated if it carries the argument**: without it a block is filled where it stands, and a second instance of it is refused with a message naming the block and the argument to add. A blueprint is pruned from the finished document whether it was used or not, and wherever it stands — a `table:`/`image:` block flagged in the content included. A blueprint may live in `<section:template>` or, flagged this way, anywhere — see [rdf.md](./rdf.md) for the lookup rules when a name exists in both places. The argument belongs on the opening tag only. **It has no effect on a `section:`**: a Word section is filled where it stands, cannot be repeated, and stays in the finished document even when the report document never names it — see *Conditional content* in [rdf.md](./rdf.md) for what that means for `_if_`.

### Example:

`<a template>
Foo
</a>`


 - `breakbefore` (not used in Powerpoint)

Puts a page break in front of the block — in front of **every instance except the first**. Instance 1 starts wherever the blueprint stands and needs no break to get there; the ones that follow it do. So a block flagged this way but used only once comes out with no page break at all, and if the first one is to start on a fresh page too, the template says so itself with a break of its own in front of the blueprint.

### Example:

`<a template breakbefore>
Foo
</a>`


 - `takeindent` — on a **marker** tag (not used in Powerpoint)

Content added at the marker takes the marker's **indentation**. A blueprint carries the indent of wherever it was written, and `<section:template>` is nowhere in particular, so without this a block added at a marker deep inside a subsection arrives at the left margin between paragraphs that sit well inside it.

The flag goes on the marker rather than on the block because the marker is what donates: one blueprint is added at many markers of many depths, and only the marker knows which of them it is. It is read per marker, so a flagged and an unflagged marker in the same template do not affect each other.

The shift is **relative**. Everything added moves by the same amount — the marker's indent less the block's own first line — so a block that indents internally keeps its shape rather than being flattened onto a single measurement, and a table inside it moves with its caption. An indent is never driven below zero. The marker's own indent is read as Word shows it, whether it is written on the paragraph or comes from its style.

Only the indentation is taken; everything else — the style, the fonts, the colours, the spacing — is still the block's own, unless the marker also writes `takestyle`. See *Markers and adding content* in [rdf.md](./rdf.md).

### Example:

`<marker:content takeindent/>`

 - `takestyle` — on a **marker** tag (not used in Powerpoint)

Content added at the marker takes the marker's **paragraph style**. Every added paragraph still in the default style (Normal) wears it; a paragraph whose block chose a style of its own — a caption, a list item, a heading — keeps it, and so does a paragraph that shows nothing. Only the style name is taken: the marker's direct formatting and the formatting of its characters are not, a run keeps its own, and paragraphs inside a table are left alone. A marker in the default style changes nothing. With `takeindent` the style is applied first, so an indent the style brings is not counted twice. See *Markers and adding content* in [rdf.md](./rdf.md).

### Example:

`<marker:content takestyle/>`

 - `highlight` — on an **item** tag (Powerpoint only)

Marks the one box of a section slide that shows how the current item looks. The boxes are numbered with `id=`, which here says which item a box shows. See *Section slides* in [rdf.md](./rdf.md).

### Example:

`<item:chapter id=2 highlight/>`

 - `style=NAME` — on a **text** tag that holds source code

The [Pygments style](https://pygments.org/styles/) the listing is coloured
with, `default` unless the tag names one. The colours belong to the template
because the background does: a dark box wants a dark style. See *Source code*
in [rdf.md](./rdf.md).

### Example:

`<text:code style=monokai/>`

 - `loop`, `autoplay`, `mute`, `hide`, `fullscreen`, `volume=N`, `trimstart=N`, `trimend=N` — on a **video** tag (Powerpoint only)

The **Playback arguments**: what PowerPoint's Playback panel offers for a movie, written on the tag so that every video built from that blueprint behaves the same way — which is where such a decision belongs, next to the size and the position the template also gives it. The five flags may stand bare, as a flag does, or carry a value: `loop` and `loop=yes` are the same, `loop=no` is the opposite. The three numbers are plain — a percentage for `volume`, seconds for the two trims — and carry no unit.

Any of them can also come from the report document, as a *modifier* of the same name, and the document wins: a blueprint that loops holds a video that does not, if that one video says `loop: no`. What each option does, and what happens to a value that cannot be read, is in *Videos* in [rdf.md](./rdf.md).

### Example:

`<video:generic autoplay loop mute volume=30/>`

### Fixed tag naming
These tags are predefined
 - Sections – `section:foo` - used in Word, together with `subsection:...`, `subsubsection:...`, `sub3section:...`, `sub4section:...`, `sub5section:...`. The ladder is mandatory and has no gaps: to nest at depth two the depth-one parent has to be written.
 - Images – `image:foo`
 - Videos - `video:foo` (Powerpoint only)
 - Tables – `table:foo`
 - Markers – `marker:foo`
 - Items – `item:foo` (Powerpoint only): the boxes of a section slide, see `highlight` above
 - Comments - `comment`
 - Text - `text:foo` - in general everything might be a text, so `text` is not reserved, but good practice. An **open/close** `text:` block in `<section:template>` keeps several paragraphs together, and any tag standing inside it is a *placeholder* the report document fills by name — see *Text blocks and their placeholders* in [rdf.md](./rdf.md). Name a placeholder `<placeholder:one/>` rather than `<one/>`: a bare name shares its space with the source keys (`file`, `text`, `date`, `parfile`, `from`, `rows`) and the lengths (`width`, `height`, `top`, `left`, `bottom`, `right`), and a slot called `<text/>` will be read as one of those instead. A placeholder the document never names is removed with the rest of the markup.
 - Ignore - `<ignore:foo all below/>` - everything after it in that section is left alone, tags and all. Written for a documentation section that shows tags as text and would otherwise report them as errors; it takes **both** arguments or it does nothing.
