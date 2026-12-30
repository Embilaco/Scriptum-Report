# The report document

The *report data file* is a YAML document (`.yaml`) that connects content with
a template. It is the fuel for the driver Scriptum: what to put where. The
template owns how the report looks; the document owns what it says.

The tags described in [tags.md](./tags.md) are the **addresses** the document
writes against: `section:title` in the document is the `<section:title>` tag in
the template, `head` is `<head/>`.

> Scriptum used to read a hand-written line format with the extension `.rdf`.
> That format is gone; `ReportDataFile` reads `.yaml` only and refuses anything
> else with a message. Every construct of the old format has an equivalent
> below, written as YAML structure instead of prefix characters — and
> `scripts/rdf2yaml.py` converts an existing `.rdf` base into a starting
> point, marking what needs a human with `# CHECK:` comments (see
> [tools.md](./tools.md)).

On a first read, take *The whole format on one screen* and *General rules*,
then look up the rest when a document needs it: the sections after them are a
reference, ordered as a document is (settings, content, global content,
values).

## The whole format on one screen

```yaml
_scriptum_:
  version: 5
  documenttype: docx
  datadir: ./data

_global_:                              # a mapping: no dashes, no repeats
  report:id: ID 4711
  report:status: Draft

_content_:
  - section:title:
      - report:product_name: A pudding
      - image:mainmodel: {file: pudding.jpg}
      - date:creation: {date: now}

  - section:instruction_bc:
      - text:description: These are the cooking instructions

      - subsection:instruction:
          - head: Instruction 1
          - marker:content:
              - image:generic: {file: instruction1.png, description: instruction one}

      - subsection:instruction:            # second instance -> a clone
          - head: Serving
          - marker:content:
              - _include_: 'fragments/serving-*.yaml'
```

Three ideas carry everything:

- **One entry, one address.** Every item in a content sequence is a mapping
  with exactly one key, and that key is an address — `namespace:name`, spelled
  the way the template spells its tag.
- **The value's kind says what the entry is.** A *sequence* is a body (a
  section, or the list of things to add at a marker); a *scalar* or a *mapping*
  is a fill; *nothing* (`- section:x:` with no value) is a container with an
  empty body.
- **Repetition is what the sequence is for.** Writing the same address twice in
  one parent means two instances — the second `subsection:instruction` above is
  a second, cloned subsection. Nothing is renamed; instances are numbered in
  the order they are written.

## General rules

- Keys — addresses, reserved keys, modifier names — are **case-insensitive**;
  values keep their case. In a fill, a key repeated in another case (`width`
  and `Width`) is named in a `WARNING:` and the first one is used; the same
  key repeated letter for letter is an error, and so is either inside `_if_`.
- An address is made of segments separated by `:`; each segment starts with a
  letter and contains only letters, digits, `_` and `-`. No address begins with
  `_`, which is what keeps the reserved keys (`_scriptum_`, `_global_`,
  `_content_`, `_include_`, and `_if_` with its `_test_`, `_then_` and
  `_else_`) out of every author's way.
- The document is **executed top to bottom**. A container comes before its own
  children, and moving an entry can change the output even when the entry
  itself did not change (PowerPoint in particular carries a "current slide"
  through the list).
- Indentation is structure, as in every YAML file. Two spaces per level is the
  convention used here; be consistent within a file.
- A document with mistakes is refused **as a whole**, with every problem
  listed — file, line, column and the path through the document — rather than
  the first one only.
- A **warning** refuses nothing. It says the document is right and something
  in it came to nothing — an `_include_` that brought no entries (see
  *Includes*), a test that could not be decided (see *Conditional content*)
  — and is printed as a `WARNING:` line with the same position and path
  while the document loads.

## Settings — `_scriptum_`

A mapping in the root document, and only there. Unknown keys are an error.

| Key | Value | Notes |
|---|---|---|
| `version` | integer | required; `5`, and no other number is read. The version of the YAML syntax, not of Scriptum (*The format version* below) |
| `documenttype` | `docx` or `pptx` | required; it selects the section ladder below |
| `datadir` | path | where `file:` values are looked up; must exist; **relative to the document** |
| `dateformat` | strftime pattern | default `'%Y-%m-%d'`, used by `{date: today}` |
| `datetimeformat` | strftime pattern | default `'%Y-%m-%d %H:%M:%S'`, used by `{date: now}`, by timestamps and by timestamps in parameter files |
| `nvseparator` | one character | between name and value in parameter files, default `:` |
| `csvseparator` | one character | between CSV columns, default `;` |
| `floatformat` | Python format spec, or `auto` | how a float the **document itself** carries is written, default `.6g` — six significant digits, no width; `auto` keeps the precision each number was written with. A number read out of a file is not written with it: a CSV cell and a parameter say what their file said unless a `format` beside the value says otherwise |
| `documenttitle` | text | default `Autoreport` |
| `fit` | mapping | how a text from a file is fitted into its box, see *Fitting a text into its box* below; left out, every default holds |

See <https://docs.python.org/3/library/datetime.html> for the strftime
patterns; an empty pattern, or one `strftime` rejects, is refused.
`floatformat` is checked the same way against Python's own `format`: an empty
spec, or one it cannot use, is refused where it is written rather than ending
the run on the first number of the render. There is
deliberately no `timeformat`: times come from `datetimeformat` or from a
`format` on the value.

**The size of a text.** Any text takes a `fontsize` beside it, in
PowerPoint and Word, in a text box, a placeholder or a paragraph:
`- title: {text: Results, fontsize: 32pt}`. Everything else of the font stays
the template's, and only the text this value wrote is sized.

**Fitting a text into its box.** A text from a file — a listing, a
`file:` text, a `parfile:` value — is fitted the way PowerPoint's own "resize
shape to fit text" fits: a box as high as its insets and its lines, a wrapped
line counting as a line. When the text does not fit, this happens in order:

1. too wide: prose wraps as it always does; code is shrunk until its longest
   line fits, down to `minsize`, and below that its lines are broken
   (`wrap`), a continued line indented one step past its line;
2. too high: in PowerPoint a box at a marker grows down to the marker's
   bottom (`grow`), a placeholder keeps its size; then the text is shrunk,
   down to `minsize`. In Word the height does not matter: a listing runs on
   over the page, and one of up to `keeptogether` lines is kept on one page;
3. still too high: the text stays at `minsize` and runs over, and the run says
   so (`overflow: warn`) or stops (`overflow: error`). Nothing is ever cut.

A fit never enlarges: a short text keeps the template's size and its box gets
shorter. A `fontsize` on the value is taken as written, and the box is fitted
around it.

```yaml
_scriptum_:
  version: 5
  documenttype: pptx
  fit: {minsize: 10pt, wrap: yes, grow: yes, keeptogether: 15, overflow: warn}
```

| Key | Default | Meaning |
|---|---|---|
| `minsize` | `10pt` in PowerPoint, `8pt` in Word | the smallest size a text is shrunk to |
| `wrap` | `yes` | code too wide at `minsize` is broken; `no` lets it run over |
| `grow` | `yes` | PowerPoint: a box at a marker grows down to the marker's bottom; `no` keeps the template box's height |
| `keeptogether` | `15` | Word: a listing of up to this many lines is kept on one page; `0` never |
| `overflow` | `warn` | `error` stops the run when a text does not fit at `minsize` |

Measured against PowerPoint, the box heights agree to a hundredth of a
centimetre. The width of a line is measured with the font where its file is
found (Windows, macOS); elsewhere it is reckoned from the characters, which is
exact for the usual monospaced fonts of code and close for prose.

**The format version.** `version` says which *syntax* the document is written
in: which keys there are and what they mean. It is not the version of Scriptum
and does not follow it. A release of Scriptum that leaves the syntax alone
leaves this number alone, so it stays the same over many releases; it goes up
only when documents have to be changed. Scriptum reads exactly one version,
`5`, and refuses every other number with a message.

| `version` | Syntax |
|---|---|
| 3 | the retired `.rdf` line format; `scripts/rdf2yaml.py` converts it |
| 4 | the first YAML format |
| 5 | version 4 without the source key `numbering` |

To bring a version 4 document up to date, write `version: 5` and remove
`numbering` where it is used. Nothing else changed.

**What `floatformat` reaches.** A float the document itself carries — a
scalar such as `- ratio: 0.8713` — and nothing else. A number read out of a
file is written as that file wrote it: `0.3` in a CSV cell is `0.3`, and
`Mass:4.0386641E-03` in a parameter file is `4.0386641E-03`, neither
reformatted nor rewritten the way Python writes a float. Say how such a
number is written with a `format` beside the value (*Mappings* below),
`format: auto` included. Until 2026-12-07 the default was `7.4f` and it
reached every float of every table as well, which wrote `0.3` as `` 0.3000``
and that mass as `` 0.0040``; `floatformat: '7.4f'` brings that spec back for
the document's own floats.

**Why the defaults are ISO 8601.** A document that says nothing about formats
renders `2026-08-23` and `2026-08-23 14:05:09` — the same in every process,
on every machine, unambiguous between day and month, and sortable. Until
2026-08-23 the defaults were the C library's locale forms `'%x'` and `'%c'`:
in a plain Python process those are the C locale (`08/23/26`,
`Sun Aug 23 14:05:09 2026`, US order and English weekday), but they change
the moment the host process calls `locale.setlocale` — a notebook, a GUI, a
service — so the same document rendered `23/08/2026 14:05:09` there. A
report's dates should not depend on who launched the process.

What you can do instead, per document or per value:

- set `dateformat` / `datetimeformat` in `_scriptum_` to whatever house style
  the report wants — `'%d. %b %Y'`, or `'%x'` / `'%c'` if the locale's own
  forms are wanted knowingly;
- give one value its own `format`: `{date: now, format: '%H:%M'}`;
- for a literal date that must appear exactly as written, write it as text —
  `date:published: 01. August 2020` is a string, not a date.

## Content — `_content_`

A sequence of entries. How deep an entry sits decides what it must be called:

- **Word (`docx`)** has a mandatory ladder, `section` → `subsection` →
  `subsubsection` → `sub3section` → `sub4section` → `sub5section`. An entry at
  the top level must be a `section:…`, one inside it a `subsection:…`, and so
  on. A gap cannot be written: to nest at depth two you have to write the
  depth-one parent.
- **PowerPoint (`pptx`)** has one level, the slide, addressed by its **layout
  name**: `TitleSlide:`. Every mention of a layout is a new slide.

A **container** (a section or a slide) has a sequence as its value. Its first
instance fills the block the template already contains.

**Naming the same address twice in the same parent requires the template tag
to carry the `template` argument.** Such a block is a *blueprint*: it is never
content, every instance of it is a clone -- the first included, standing
exactly where the blueprint stands -- and the blueprint itself is removed at
the end, used or not. A block without the argument can be filled but not
repeated; a second instance of one is refused with a message naming the block
and the argument to add. Each further instance is placed directly behind the
one before it, so anything the template holds between two blocks stays behind
all of them. PowerPoint copies always.

**An address is positional: the block has to be in the template at that
place.** The document nests the way the template nests, and every entry is
looked up inside the parent that was named — so a `sub3section:step` written
under `subsection:beta` finds nothing when the template holds
`<sub3section:step>` under `subsection:alpha` instead. Nothing is searched for
document-wide here. The entry, and everything under it, is dropped, and the
run says so — one line naming the block, the parent that does not hold it and
the parent that does:

```
WARNING: Nothing to apply at <the address you wrote> - 'subsection:beta' holds no
'sub3section:step'; it stands under <where it really is>, and an address is positional
```

followed by one `cannot find parent structure` for each task that depended on
the entry: every fill inside it, and any marker `add`. So every element you
mean to address needs a blueprint of its own, standing under the parent the
document will name it under, and carrying a name that is unique in the
document — the marker lookup below has nothing but the name to go on.

**A marker is the one way to place content that is nowhere in the template
already.** Unlike a container address, a marker entry is looked up by *name*
across the whole document, so it reaches a blueprint wherever one stands; and
a blueprint that belongs to no section of its own lives in
`<section:template>`, the section at the end of a template that holds nothing
but blueprints. That is what it is for — see *Markers and adding content*
below.

A **fill** has a scalar or a mapping as its value — see *Values* below.

### Markers and adding content

A marker is an entry in the `marker` namespace whose value is the sequence of
things to add at the `<marker:name/>` tag of the template:

```yaml
- subsection:instruction:
    - head: Instruction 1
    - marker:content:
        - image:generic: {file: instruction1.png, description: instruction one}
        - table:generic: {file: tools.csv, description: {from: row1}}
```

Each entry inside a marker creates a new element from the template block its
address names — `image:generic`, `table:generic` — and places it *before* the
markers paragraph.
The block may live in `<section:template>` or carry the `template` argument
anywhere in the document; if the same name exists in both places, the template
section wins and the run warns about the ambiguity. A fill *outside* a marker
never creates anything: it targets something the template already contains.
Markers may repeat and may interleave with fills.
Anything added at a marker takes its formatting from the block in the
template, not from the marker — the template owns how a thing looks, and the
block is where that was decided.

In PowerPoint, a text added at a marker is a copy of its template box: font,
size, colour, bullets, alignment, fill and outline. Only the size of the box is
not copied. It is as wide as the marker, or as the `width` given with the text,
at most up to the marker's right edge; several boxes of one template share that
width in the proportions they were drawn in. Every line of the text is a
paragraph of its own, and the box starts at the height it was drawn with and
grows with the lines down to the marker's lower edge.

**Indentation is the exception a template can ask for.** A blueprint carries
the indent of wherever it was written, and `<section:template>` is nowhere in
particular, so a block added at a marker deep inside a subsection arrives at
the left margin between paragraphs that sit well inside it. A marker that
writes `takeindent` donates its own indentation to whatever is added there:

```
<marker:content takeindent/>
```

Everything added moves by the same amount — the marker's indent less the
block's own first line — so a block that indents internally keeps its shape,
and a table moves with its caption. Nothing else is taken: the style, the
fonts, the colours and the spacing stay the block's own unless the marker also
writes `takestyle`. The flag sits on the
marker because the marker is the donor: one blueprint is added at many markers
of many depths, and only the marker knows which of them it is. Word only — a
PowerPoint paragraph indents by outline `level`, which is not a measurement.

**A marker can lend its paragraph style as well.** A marker that writes
`takestyle` gives its style to whatever is added there:

```
<marker:content takestyle/>
```

Only the style *name* is taken. Every added paragraph still in the default
style (Normal) wears the marker's style. A paragraph whose block chose a style
of its own, such as a caption, a list item or a heading, keeps it, and so does
a paragraph that shows nothing (the emptied paragraph of the block's opening
tag, a page break). The marker's direct formatting and its character formatting are
not taken: the first carries list membership and section breaks, the second
belongs to the `<marker:.../>` text, which never shows. A run that sets its
own colour or weight keeps it, and paragraphs inside a table keep the table's
look. A marker in the default style has nothing to give. Combined with
`takeindent` the style is applied first, so an indent the style brings is not
counted twice. Word only.

### Includes

```yaml
- _include_: sections/intro.yaml
- _include_: 'fragments/part-*.yaml'
```

`_include_` is legal wherever an entry is: in `_content_`, in a section body,
inside a marker. The fragment's entries are spliced **where the entry sits**,
so the including document decides where they land and at which level — a
fragment is a bare sequence of entries, carries no settings and no `_global_`,
and can therefore be included in more than one place, or twice in the same
place (each copy becomes its own numbered instance).

- A path is relative to the **file doing the including**, not to the working
  directory.
- Glob matches are sorted, so a run is reproducible.
- A path written out that does not exist, an `_include_` with no value, and
  a file that is still open further up the include chain (a cycle) are
  errors; including depth is capped at 10.

**An include that brings nothing is a warning, not an error.** Two cases
splice nothing and leave the document loading:

| Written | Found | Result |
|---|---|---|
| `- _include_: 'fragments/part-*.yaml'` | the glob matches no file | **warning**, nothing included |
| `- _include_: sections/intro.yaml` | the file is there and is empty — no bytes, or nothing but comments and blank lines | **warning**, nothing included |
| `- _include_: sections/intro.yaml` | no such file | error |
| `- _include_:` | no value | error |

The line between them: a glob asks for *whatever is there*, and a fragment
that exists is the file that was named — nothing being in it is an answer. A
missing value and a named file that is absent are mistakes in the document.
So a glob is the way to write a chapter that may or may not be there:

```yaml
- section:results:
    - _include_: 'results/run-*.yaml'      # none yet: a warning, and an empty section
```

The warning names the include that caused it, in the file that wrote it:

```
WARNING: report.yaml:49:15  at _content_ > section:results > _include_
  'results/run-*.yaml' matched no files - nothing is included here
```

and one empty file among the matches of a glob is named with the pattern
that found it, the others being included as usual. Nothing else changes:
the entries around such an include are numbered as if it had not been
written, and a container or marker left with nothing in it is the empty body
the format allows anyway. A fragment that holds an empty sequence, `[]`,
says so on purpose and is included without a word. *Empty* is meant
narrowly: a fragment holding a bare `---`, `~` or `null` has something
written in it that is not a sequence of entries, and is refused like any
other fragment of the wrong shape.

`ReportDataFile.warnings` holds the same lines as strings, the way `errors`
holds the errors. When a document is refused for an error, its warnings are
listed after the errors in the same message. (Until 3.0.0 both cases refused
the document.)

Includes exist for **reuse**: a chapter such as *experimental results* that
recurs across reports with the same structure and different content is written
once and pulled in wherever it is needed.

### Conditional content

```yaml
- section:results:
    - _if_:
        _test_: {parfile: SomeParameters.nv, parameter: ValueX, is: 1}
        _then_:
          - subsection:run2:
              - table:results: {file: run2.csv}
        _else_:
          - text:note: 'ValueX is not 1.'
```

`_if_` is legal wherever an entry is — in `_content_`, in a section body,
inside a marker, in a fragment — and takes a mapping of three keys:

| Key | Value | |
|---|---|---|
| `_test_` | a value and what is asked of it | required |
| `_then_` | a sequence of entries, read when the test holds | at least one |
| `_else_` | a sequence of entries, read when it does not | of the two |

The entries of the branch that holds are spliced **where the `_if_` sits**,
exactly as an include's are: at that level, in that position, numbered with
their neighbours. The other branch is as if it had not been written. An
`_if_` with only `_else_` reads as *unless*; a branch may hold another
`_if_`, and an `_include_`.

**The test** is a value written the way a fill writes one — one source key
and what belongs to it — with one or more operators beside it:

| Source | Asks about | Operators |
|---|---|---|
| `parfile` with `parameter` | one parameter of a `name:value` file | all |
| `file` | whether a file under `datadir` is there | `exists` only |
| `date` | a date, as the moment it is | all but `exists`; see below |

Nothing else can be tested. In particular not `text`: a text the document
itself carries is known when the document is written, so a test of it
decides nothing.

| Operator | True when | Operand |
|---|---|---|
| `exists` | the file — and for a `parfile` the parameter — is there; with `no`, when it is not | `yes` or `no` (`on`/`off`/`1`/`0` read the same) |
| `is` | the value equals the operand | a value |
| `isnot` | it does not | a value |
| `in` | it equals one of the operands | a list: `in: [done, finished]` |
| `greaterthan` | it is greater | a number; for a `date`, a date |
| `lessthan` | it is less | a number; for a `date`, a date |
| `atleast` | it is greater or equal | a number; for a `date`, a date |
| `atmost` | it is less or equal | a number; for a `date`, a date |

Several operators in one test must **all** hold, which is how a range is
written: `{parfile: run.nv, parameter: Ratio, atleast: 0, lessthan: 1}`.

```yaml
_test_: {file: run2.csv, exists: yes}                          # a file is there
_test_: {parfile: job.nv, parameter: Status, in: [done, completed]}
_test_: {parfile: job.nv, parameter: Errors, exists: no}       # no such parameter
_test_: {parfile: job.nv, parameter: Mass, lessthan: 0.005}
_test_: {date: today, in: [Saturday, Sunday]}                  # a weekend
_test_: {date: today, atleast: 2027-01-01}                     # from that day on
```

How a test is decided:

- **Numbers compare as numbers.** Where both sides read as a number they
  are compared as numbers, so `is: 1`, `is: '1'` and `is: 1.0` all match a
  parameter written `1`.
- **Words compare without regard to case**, and without the blanks around
  them: `is: completed` matches `COMPLETED`.
- **A parameter is compared as the file wrote it**, not as a fill would
  write it. A fill turns `Count:123456789` into a date (*Parameter files*
  below); a test asks about the number, and its answer does not move with
  `datetimeformat`.
- **A value that is missing makes the test false, with a warning** — a
  `parfile` that is not there, a parameter the file does not hold —
  whatever the operator. Under `isnot` too: a value nobody could
  read is not "not 1". The one operator that asks about exactly this is
  `exists`, and a test carrying it is not warned about.
- **A value that is no number cannot be ordered**: `greaterthan` and its
  three relatives are then false, with a warning.
- **A file is asked whether it is there, and nothing else.** What a file
  says is not a test: ask for a parameter in a file, or whether the file
  exists. Any operator but `exists` beside `file` is an error.
- **A date is a moment, not a text**, and is asked in two ways:
  - *by name* — `is`, `isnot` and `in` take the name of a weekday or of a
    month, in English, in full or by its first three letters, in any case:
    `is: Monday`, `in: [Saturday, Sunday]`, `is: December`. Anything else
    there is an error.
  - *against another date* — `greaterthan`, `lessthan`, `atleast` and
    `atmost` take a date written the way `date` takes one (`2027-01-01`,
    `2027-01-01 12:00:00`, `today`, `now`, a Unix timestamp), and the two
    are compared as moments. A bare number there is a timestamp.

  `today` is the day from its first second, on either side, so one day is
  asked for as a range: `{date: today, atleast: 2026-12-18, atmost:
  2026-12-18}`.
- **`format` is refused in a test.** It says how a value is written, and a
  test compares what the file wrote, or a date as the moment it is. To
  compare a parameter loosely, write the range:
  `{parfile: job.nv, parameter: Mass, atleast: 0.0035, lessthan: 0.0045}`.
- `true` and `false` are refused as operands, as they are as values
  everywhere; quote the word if it is meant.

```
WARNING: report.yaml:12:19  at _content_ > section:results > _if_ > _test_
  'ValueX' is not in 'SomeParameters.nv', so the test is false
```

**A test is evaluated when the document is read**, like a date — not when
the report is typeset. A file written between the two is not seen.

**The branch that is not taken is still checked.** A document with mistakes
is refused as a whole, and a branch is part of the document: an address off
the ladder or a value without a source is reported in either branch, not on
the day the condition flips. Two things are not done there, both on
purpose: an `_include_` is checked for what it says but not followed —
whether its file exists is as likely as not what the condition is about —
and no warning is said about what came to nothing in a branch that is not
in the document.

A test that is written wrongly — no operator, an unknown one, two sources,
a word where `greaterthan` wants a number — is an error like any other, and
refuses the document.

**A value chosen by a test.** Where a fill takes a value, `_if_` can stand
in its place and choose it. The keys are those of the entry, with a value in
each branch where the entry has a sequence of entries:

```yaml
_global_:
  report:status:
    _if_:
      _test_: {parfile: job.nv, parameter: Status, is: completed}
      _then_: Final
      _else_: Draft
```

This is the only way to make a fill in `_global_` conditional, and in
`_content_` it is the alternative to an `_if_` entry around the fill. It
works for a modifier as well, such as one placeholder of a text block. A
branch is read as the fill would read it, so it takes every form a value
takes: `{parfile: ..., parameter: ...}`, `{file: ...}`, a date, another
`_if_`. The `_if_` stands alone in the value; anything beside it, such as a
`width`, goes into the branches.

- The test is decided as above, when the document is read, and the branch
  not taken is checked in the same way.
- **A branch that is missing fills the empty string, with a warning.** An
  `_if_` with no `_else_` whose test is false fills `''` and says so; so
  does one with no `_then_` whose test is true. Write `_else_: ''` to ask
  for the empty string without the warning.
- **A picture, video, table or colour with a missing branch fills
  nothing**, with a warning. There is no empty one of those, so the
  template keeps what it has.

**`_if_` is not read as an entry of `_global_`.** `_global_` is a mapping,
so the key could be written there once and never twice; its branches would
have to be mappings of address to value where the branches here are
sequences of entries; and a global fill has no position, where a condition
is read where it stands. Written there anyway, `_if_` is refused with a
message pointing to the value chosen by a test above.

**A limitation in Word: `_if_` does not remove a section.** A Word section is
special. It stands in the template with its own page setup, headers and
footers, and it is filled where it stands, never cloned. A `section:` entry in
the branch that is not taken is therefore only not *filled*: its tags are
cleared, but the section stays in the finished document with its page, its
headers and footers, and whatever words the template gives it. The same is
true of every section the document does not name, `section:template` excepted.
So let both branches fill the **same** section:

```yaml
- _if_:
    _test_: {parfile: job.nv, parameter: Status, is: completed}
    _then_:
      - section:result:
          - head: The run is completed
    _else_:
      - section:result:
          - head: The run has failed
```

or put the `_if_` inside a section, around subsections whose tags carry
`template`: those are clones, and an unused one is removed. In PowerPoint the
limitation does not exist, every slide being a copy of its layout.

**For a chapter that is simply there or not, an `_include_` with a glob is
shorter**: `- _include_: 'results/run-*.yaml'` includes what it finds and
warns when it finds nothing (*Includes* above). `_if_` is for the cases a
file's presence does not decide — a parameter, a status, a threshold — and
for saying something *instead*.

## Global content — `_global_`

A mapping in the root document. Each address in it is filled **everywhere** in
the document where the tag occurs — headers, footers and body alike, every
clone included — and it is applied **after** everything else. It is a mapping
rather than a sequence because each address there is filled once, everywhere;
there is nothing for a repeat to mean. For the same reason the `_if_` *entry*
is not read here; a *value* can still be chosen by a test (*A value chosen by
a test*, under *Conditional content* above).

```yaml
_global_:
  report:id: ID 4711
  report:status:
    _if_:
      _test_: {parfile: job.nv, parameter: Status, is: completed}
      _then_: Final
      _else_: Draft
  date:creation: {date: now, format: '%d. %b %Y'}
```

## Values

A fill's value is either a **scalar** or a **mapping with one source key**.

### Scalars

```yaml
- head: Serving              # the string
- report:version: 1.0        # the float; `1` with the default `.6g`
- value:count: 42            # the int
- rf2: ''                    # the empty string
```

A scalar is typed by YAML, not by quoting — `Serving` and `'Serving'` are the
same string. Quoting is still the recommended house style for prose (see
*Quoting* below), and it is **required** when the text contains characters YAML
reads as structure.

`true`/`false` are refused as values (quote the word if you mean it), and a
colour target (`color`, or any `color:…` address) reads its value as a colour:
a name (`red`, `steelblue`), six hex digits with or without `#` (`ff0000` —
unquoted `#ff0000` is a YAML comment), or `rgb(255, 0, 0)`. An unrecognised
colour is an error rather than silently black.

A colour paints the text it stands beside, as a modifier:
`title: {text: Draft, color: B00020}`. As an entry of its own, `- color: B00020`,
it paints nothing, and the run says so in a WARNING.

A colour may also come from a parameter file:
`title: {text: Draft, color: {parfile: brand.nv, parameter: Main}}`. The value
is read as the file wrote it, in any of the forms above, so `Main:012345` keeps
its zero. A value that is not a colour is an error; a file or a parameter that
is not there is a WARNING, and the text keeps the template's colour. Besides
`parfile`, only `text` can hold a colour (`color: {text: red}`); any other source
key is an error, and so is a `format` beside it.

### Mappings: where the bytes come from, and how

Exactly **one source key**, its companions, and any number of modifiers:

| Source key | Meaning | Companions |
|---|---|---|
| `file` | a file under `datadir` | `format` (a number format; a table only) |
| `parfile` | one parameter from a `name:value` file | `parameter` (required), `format` |
| `text` | an explicit string | — |
| `date` | a date or time | `format` (a strftime pattern) |
| `from` | a value read out of the table itself, e.g. `row1` | — |

**`format` means one thing wherever it stands**: how *this* value is written,
in place of the setting that would otherwise decide it. A strftime pattern
beside a `date`, and a Python number
format — `'5.2f'`, `'.3e'`, `'.4g'`, `'.1%'` — beside a `parfile` or the
`file` of a table, which is the only thing that formats a number a file
holds: without it the number stands as the file wrote it. It is checked where
it is written, so a spec Python cannot use is an error on that line instead
of a `ValueError` from the middle of the render. Quote it: an unquoted `7.4`
is a number to YAML, where `7.4f` is already text.

**`format: auto` has the spec chosen from the numbers themselves.** The
decimals are the most any one number needs to come out as it was written,
capped at six places: a mass written `4.0386641E-03` comes out `0.004039`,
and `0.3` stays `0.3`. A table decides **per column**, the columns of a
result table being different quantities, and that is what `auto` is for: a
column written the one way lines up, where without it every cell stands
exactly as the file wrote it. A run of whole numbers stays whole; and where
the cap
would cut a number to fewer than two significant digits — `1.2e-06` would
be `0.000001`, which no longer says *which* millionth — the whole run goes
to e-notation instead. One spec per column costs trailing zeros on the
shorter cells: a column holding `4.0386641E-03` beside `1.5` writes the
second `1.500000`, which is what makes the column line up. Where that is not
wanted, the explicit spec is.

**What the namespace of the address says, the source key does not repeat.** A
`file:` under `image:` is an image, under `text:` a text file, under `table:` a
CSV, under `video:` a movie. The address says *what* the bytes are, the mapping
says *where* they come from.

File-backed values — text files, parameter files, CSVs — are read as **UTF-8**
on every platform. (Until 2026-08-24 text and parameter files were read in the
platform encoding, so the same document rendered umlauts differently per
machine; a legacy ANSI-encoded file with non-ASCII content now fails loudly
instead of appearing to work.)

### Text

```yaml
- text:foo: a foo text                 # text as is
- text:foo: {file: somefoofile.txt}    # text read from a file
- text:foo: |                          # several lines, breaks kept
    First line.
    Second line.
```

`"double quotes"` process `\n` escapes; single quotes and plain scalars do
not; a block scalar (`|` keeps line breaks, `>` folds them) is best for
genuinely multi-line text.

#### Text blocks and their placeholders

A `text:` block in `<section:template>` is several paragraphs the template
keeps together — a standard clause, a disclaimer, a form of words — and a
document adds it at a marker. The block **already carries its text**, so
there is nothing for the document to supply except the gaps left in it. Those
gaps are ordinary tags standing inside the block, and the document names them
one by one:

```
<text:complex>                            - marker:content:
We may add more complex texts with            - text:complex:
a <placeholder:one/> or a                         placeholder:one: a first one
<placeholder:two/>                                placeholder:two: {file: note.txt}
or further text with more targets…
</text:complex>
```

Each entry is a [modifier](#modifiers), matched to a tag by the name the
template spells. It takes any form a value takes, so a placeholder may come
from a file, a parameter file or a date just as a plain fill may.

This is the one address that needs **no source key**: `file:`, `text:` and
the rest name where bytes come from, and a text block has its bytes already.
Every other namespace still requires one — for a picture or a table a missing
source is a real mistake, and the run still says so.

Writing a value **at the block** rather than at a placeholder — `- text:complex:
some words` — puts it nowhere, and the run says that too:

```
WARNING: 'text:complex' is a text block and carries its own text, so 'some words'
is written nowhere - name one of its placeholders instead: placeholder:one, placeholder:two
```

The document alone cannot be checked for this: `- text:green: some words` is
the same line and perfectly right when `<text:green/>` is a plain tag rather
than a block. Only the template says which it is, so only the run can tell
you.

A placeholder the document does not mention is **blanked**: the tag is
removed and the prose closes over the gap. Nothing is reported, because a
block is prose and a half-filled one is still prose; a visible
`<placeholder:two/>` in a finished report is the worse outcome.

Naming is free — `<placeholder:one/>` and a bare `<subtitle/>` are matched
the same way — but a bare name shares its space with the source keys and the
lengths (`file`, `text`, `date`, `parfile`, `from`, `rows`, `width`,
`height`, `top`, `left`, `bottom`, `right`), and with `numbering`, which was a
source key until version 5 and is refused by name. A template that calls a
slot `<text/>` or `<width/>` will be read as saying something else. Prefer
the namespaced form; see [tags.md](./tags.md).

**A block with no placeholders at all still needs a value written at it — a
current limitation.** Such a block is prose the template owns entirely, and
the document has nothing to say about it beyond *put it here*. There is no
spelling for that. An entry needs a value, and the two ways of writing *no
value* are both refused:

```yaml
- marker:content:
    - text:standardclause:          # read as a container: "a marker adds
                                    #  elements rather than levels"
    - text:standardclause: {}       # "this needs a value"
```

What works is to write a value and let it go nowhere:

```yaml
- marker:content:
    - text:standardclause: added    # lands correctly; the run notes that
                                    # 'added' is written nowhere
```

The block is placed and filled exactly as it should be. The run says so at
**INFO**, not `WARNING` — writing at the block is the only way to add it, so
the words going nowhere is expected rather than a mistake:

```
INFO: 'text:standardclause' is a text block with no placeholders, so it carries
its own text entire and 'added' is written nowhere
```

Where the block *does* have placeholders, the same line stays a `WARNING` and
names them, because there a value written at the block is nearly always a slip.
Until there is a spelling for *nothing to supply*, either accept the INFO or
give such a block one placeholder even if the prose does not need it.

`text:prefilled` in `tests/02_basetest/docx_basic/text` is this case end to end.

#### Source code

A text becomes a **listing** — source code with syntax colours, as real text
that stays editable and searchable — at a tag named `text:code`, or at any
text tag whose entry says `language`, `lines`, `function`, `linenumbers`,
`highlight` or `continuation`:

```yaml
- text:code: {file: snippet.py}                       # language from the file name
- text:code: {file: job.inp, language: python}        # language named
- text:code: {file: shapes.py, function: Circle.area, linenumbers: yes}
- text:code: {file: run.py, lines: 10-25, highlight: 12-14, fontsize: 12pt}
- text:code:                                          # code in the document
    text: |
      _content_:
        - title: Hello
    language: yaml
```

| Modifier | Meaning |
|---|---|
| `language` | a language name [Pygments](https://pygments.org/languages/) knows (`python`, `yaml`, `c`, `fortran`, ...); without it the file name decides |
| `lines` | one range of lines of the file: `10-25`, `10-` (to the end), `12` |
| `function` | a function or class of a Python file by name, a method as `Class.method`; its decorators come with it |
| `linenumbers` | `yes` numbers the lines, with the file's own numbers for a range or a function |
| `highlight` | lines to mark, by the file's numbers: `12`, `12-14`, `3, 5-7` |
| `fontsize` | the size in points, `12pt` or `12`; everything else of the font is the template's. Works on every text, not only a listing |
| `continuation` | what a line broken for width starts with, e.g. `"»"`: set at the end of the indent of its continuation; none by default (*Fitting a text into its box* above) |

The **look is the template's**: font, colour of plain text, background and
border come from the placeholder or the template block, in PowerPoint the
width from the placeholder or the marker. The colours are those of a Pygments
style, `default` unless the tag names another — a dark box wants a dark style,
`<text:code style=monokai/>`. A highlighted line takes the style's highlight
colour. A range or a function is moved to the left margin; a whole file is
shown as written, and a tab is four blanks.

In PowerPoint every line is a paragraph of its own; in Word the listing stays
in the paragraph of its tag, the lines separated by line breaks, so a
paragraph style with shading and a border frames all of it. Text the template
writes beside the tag keeps its own look.

Colouring needs Pygments, the optional extra `pip install Scriptum-Report[code]`;
it is imported only when a listing is made. Without it, with a language
Pygments does not know, or with a file name that names none (`.inp`, `.nv`),
the listing is plain text and the run says why in a `WARNING`. `lines`,
`function`, `linenumbers` and `fontsize` work without it. A file that is not
there is named where the listing would have stood, uncoloured, and a range or a
function that cannot be found shows the whole text with a `WARNING`.

### Tables

```yaml
- table:default: {file: tools.csv, description: 'foo'}
- table:default: {file: tools.csv, description: {from: row1}}
```

The table is filled from the CSV (`csvseparator` sets the column separator).
A `description` is written wherever the template's table has a
`<table:default:description/>` child tag; `{from: row1}` takes it from the
first row of the CSV instead.

**A cell says what the CSV said.** `0.3` is `0.3`, `4.0386641E-03` keeps
those digits, a cell that reads as a whole number stays one, and a cell that
is no number keeps its text. `floatformat` does not reach a table at all:
until 2026-12-07 it did, and its `7.4f` default wrote `0.3` as `` 0.3000`` in
every table that said nothing.

`format` says how this table's numbers are written:
`{file: results.csv, format: '.3f'}`. `format: auto` gives **each column**
its own spec, read off the numbers standing in that column (*Mappings*
above), which is usually what a result table wants: a mass, a count and a
share do not share a format, and one spec down a column is what makes it
line up.

A table grows to its data: rows and columns are added when the CSV holds more
than the template's table, and each one is a copy of the row or column of the
template that plays its part, so that a table longer than its sample looks
like the sample and not like a bare new row. The words themselves land in the
runs the template put there, which is what keeps a cell's alignment, font,
size and colour the template's own.

Which part a row or column plays is what the template says in **Table
Design** (*Table Style Options*), the six boxes every table carries:

| Ticked | Says |
|---|---|
| Header Row | the sample's first row is the header |
| Total Row | its last row is the total, and has to land last |
| Banded Rows | the rows between them alternate between two |
| First Column | the sample's first column is its own |
| Last Column | its last column is its own |
| Banded Columns | the columns between them alternate between two |

Nothing is read off the sample's size: four rows with no Total Row ticked are
four body rows, not three and a total.

A table never shrinks, so a template table larger than the CSV keeps every
row and column it draws, and the cells the data does not reach are left
empty, with the formatting the template gives them. **Total Row** says the
opposite, because a total cannot sit in an empty row below the data: a sample
with one comes out exactly as long as the data, and **Last Column** does the
same for the width. Every other row and column the template drew keeps
itself, cells and all, since a template is as often a fixed layout — a
form, a table whose empty cells are part of its design — as a format
sample.

**A PowerPoint table template** is not filled where it stands: the table is
built beside the template and is exactly the size of the data, so there are
no surplus cells there to keep — none of the template's cells are in the
result to begin with, every one of them being a copy. What comes over with
them is the template's own table style and its Table Style Options, instead
of PowerPoint's default *Medium Style 2 — Accent 1*, and its column
proportions, scaled to the width the template asks for: a first column twice
as wide as the others stays twice as wide. A table *on a slide* — a table
shape with a tag in it — is filled where it stands, as Word's are.

A copied cell cannot keep a merge: the row it joins has the grid's own
cells, so `gridSpan` and the rest are dropped where a row or column is
copied. A row or column the template keeps keeps its merges with it.

### Pictures

```yaml
- image:generic: {file: seal-contours.png, description: Contours of stresses in the seal., width: 9cm}
```

Places an image from the template's `image:generic` block, with its
description if the block has one. `scale`, `width` and `height` set the size;
`top`, `left`, `bottom`, `right` offset a PowerPoint template clone inside its
marker.

A picture or video filled into a slide's own placeholder is as large as fits
the placeholder when no size is given. A `width` or `height` is used as
written, also beyond the placeholder: one of the two keeps the proportions,
both together are the size, stretched if need be. `scale` multiplies the size
that fits, and `width` or `height` win over it. The picture stays centred on
the placeholder. A size in the document replaces one in the tag.

### Videos

```yaml
- video:generic: {file: harmonic.mp4, image:poster: {file: harmonic.jpg}, description: an animated thing}
```

PowerPoint only. The poster image is mandatory — the video's size is taken
from it, because the video file itself is never opened. A video whose poster
is missing or not named is reported and left out: one `ERROR:` line names the
video, the tag and the reason, that reason stands where the video would have
been, as it does for a video file that is not there, and the run continues.

**Playback.** Seven options say how the video behaves in a slide show, each
of them an entry of PowerPoint's own Playback panel:

| Option | PowerPoint | What it does |
|---|---|---|
| `loop` | Loop until Stopped | plays again until the slide is left |
| `autoplay` | Start: Automatically | starts with the slide instead of on a click |
| `mute` | Mute | plays silently |
| `hide` | Hide While Not Playing | nothing stands there until it plays |
| `fullscreen` | Play Full Screen | plays filling the screen |
| `volume` | Volume | 0 to 100 |
| `trimstart`, `trimend` | Trim Video | seconds cut off the front and off the end |

The five flags are `yes` or `no` (`on`/`off`/`1`/`0` read the same way;
`true`/`false` are refused as values throughout this format), the other three
numbers. Each of the seven may also be written the way any modifier may —
out of a text file or out of a parameter file, `loop: {file: switch.txt}` or
`volume: {parfile: run.nv, parameter: Volume}` — so a deck can take how its
videos play from the same run that produced its figures.

The look belongs to the template, so the tag carries what every video
of that blueprint does — `<video:generic autoplay loop volume=30/>`,
see [tags.md](./tags.md) — and a modifier of the same name in the report
document overrides it for one video:

```yaml
- video:generic: {file: harmonic.mp4, image:poster: {file: harmonic.jpg}, loop: no, trimstart: 1.5}
```

What neither names is the default: a click starts the video, it plays once,
inside the slide, and at 80 percent — the volume python-pptx writes into every
movie it places, which is what PowerPoint's Playback panel then shows. A flag
that is neither yes nor no is named in a `WARNING:` line and ignored, and so
is a number that cannot be read — a file that is not there, a parameter
nothing holds; a volume outside 0 to 100 is named and taken as the nearest
end. The video file itself is never opened, here as everywhere, so nothing
knows how long it is: a trim that overshoots is PowerPoint's business.

### Section slides

PowerPoint only. A section slide lists all sections of the report and
highlights the one that starts. The template draws the boxes, as many as may
be needed at most and arranged as it likes, and numbers them:

```
<item:chapter id=1/>   <item:chapter id=2 highlight/>   <item:chapter id=3/>
```

The document writes on each section slide the item of that section only:

```yaml
- AgendaSlide:
    - item:chapter: Introduction
- TitleContent:
    - title: Why we are here
- AgendaSlide:
    - item:chapter: |
        Results
        Static load
- AgendaSlide:
    - item:chapter: {text: Outlook, time: 10 min}
```

Every slide made from that layout shows the whole list, and the n-th one has
the n-th item highlighted. The smallest `id` is the first item; gaps do not
matter, and boxes with the same `id` belong to the same item.

- **The look.** One box, any of them, says `highlight` and shows what the
  current item looks like. Fill, line, effects and text style go to the box
  whose turn it is; the highlight box looks like the first box without
  `highlight` when it is not its turn. No box moves or changes its size.
- **Several entries.** An item may have several lines, or boxes of its own
  for further entries: `time` above goes to `<item:chapter:time id=3/>`. Those
  are highlighted with the item if one of them says `highlight` as well.
- **A box without content is removed** from the slide.
- **More items than boxes** is a `WARNING:` naming the items that are not
  shown. The report is built, and a slide whose item has no box highlights
  none.
- **A slide of that layout without an item** shows the list, highlights
  nothing and is not counted: an overview.
- **Links.** Where one box of a name says `link`, say
  `<item:chapter id=1 highlight link/>`, every box of that name -- the
  entries beside it included -- jumps to the section slide of its item when
  clicked in the slide show; the current item's boxes do not jump, and on an
  overview all of them do. The link is a click action on the box, not on
  its text, so the words keep the template's look; it works in the slide
  show and not while editing.

An `item:` tag whose layout gives that name neither an `id` nor `highlight`
is an ordinary tag.

### Parameter files

```yaml
- datesim: {parfile: SomeParameters.nv, parameter: Modified}
```

Reads one parameter out of a `name:value` file (`nvseparator` sets the
separator). Lookup keys are lowercased and stripped of spaces on both sides,
so `Wall Clock Time` and `wallclocktime` are the same key. The blanks
around a value are taken off: `Title: Hello` is `Hello`, as `Title:Hello` is.
A missing parameter or file puts a message into the document instead of
stopping the run.

**Quotes in the file.** Only a single quote that *starts* a value means
anything:

| In the file | The value |
|---|---|
| `A:'abc'` | `abc` — the outer quotes are taken off, and the rest is read like any other value |
| `A:'it's'` | `it's` — only the outer two go |
| `A:don't` | `don't` — a quote inside a value is text |
| `A:"abc"` | `"abc"` — double quotes are text and stay |
| `A:'first line`<br>`last line'` | both lines, without the outer quotes: a value over several lines starts with `'` and ends at the first line that ends with `'` |
| `A:'abc`, and no later line ends with `'` | `'abc`, as written, with a `WARNING:` naming the parameter and the line |

**Empty is not missing.** Four cases, none of which stops the run:

| Written | What the fill writes | `exists` in a test |
|---|---|---|
| `Comment:` in the file — the parameter is there, its value empty | nothing (`''`); a value of only blanks is empty too | yes |
| a `parameter` the file does not hold | `Not found: 'Name'` | no |
| `parameter: ''` or only blanks — a name that is empty once spaces are taken out | `Not found: ''`, even if the file has a line without a name | no |
| a `parfile` that is not there | `file '...' not found` | no |

**How a value is read.** The file is read once and every value in it is
given a type, in this order:

- under a key that starts or ends with `title`, `name`, `createdfrom`,
  `revision` or `description` it stays the text it is — `Revision:1.01` is
  `1.01`, `Model Name:007` is `007`;
- a value of exactly 9, 10 or 13 digits is a Unix timestamp (13 digits being
  milliseconds) and is written with `datetimeformat`. That is how `Created`
  and `Modified` arrive from a platform — and it takes a count or a serial
  number of that length as well: `Count:123456789` comes out as a date in
  1973. If it is not a time, write it in double quotes, `Count:"123456789"`,
  which makes it text — the quotes are then part of it and stand in the
  report — or give it a unit or a separator. Single quotes do not help: they
  are taken off first;
- anything else that reads as a number is one, and is written as the file
  wrote it: `Mass:4.0386641E-03` is `4.0386641E-03`. Until 2026-12-07 it was
  written the way Python writes a float, `0.0040386641` — eleven digits of
  a measurement nobody asked that precision of. `floatformat` is deliberately
  not applied to a parameter: one file carries a mass, a count and a
  wall-clock time, which no single spec suits. Write a `format` beside the
  parameter to say how this one is written:
  `{parfile: job.nv, parameter: Mass, format: '.3e'}` gives `4.039e-03`, and
  `format: auto` gives `0.004039` — the number as written, cut to six
  places — which is the answer where a report wants no exponent in its
  prose. A parameter that reads as text is left alone whatever the format
  says;
- everything else is text.

A key that starts with `Number of` reads as an integer and one that starts
with `Wall Clock Time` as a float, where the value is one (`12` is then
written `12.0`); `n/a` or `10 s` under such a key is text like any other.

### Date and time

```yaml
- created: {date: now, format: '%d. %b %Y -- %H:%M:%S'}
- today: {date: today}                       # rendered with dateformat
- stamp: {date: 1231231230}                  # a Unix timestamp, datetimeformat
- fixed: {date: 2022-12-15 14:24:59, format: '%Y-%m-%d %H:%M'}
```

`date` takes *what to evaluate* and `format` the strftime pattern:

- `now` — the current date and time; `today` — the current date. Any case.
- a number — a Unix timestamp; 13 digits or more are taken as milliseconds.
- a date string. Write it **ISO 8601** (`2022-12-15`, `2022-12-15 14:24:59`),
  which needs no quotes and cannot be misread; any other form is read by
  `python-dateutil`, which takes an ambiguous `05/06/22` **month first**, and
  without `dateutil` installed only ISO and a few US-ordered forms are
  recognised at all.

Without `format`, `now` and a timestamp use `datetimeformat`, `today` uses
`dateformat`. A date is evaluated **when the document is read**, in naive
local time — no time zone is ever attached.

What is refused, with a message pointing at the line: a spec that is not a
date (no silent `01. Jan 1970`), a strftime pattern written in the `date`
slot (`{date: '%d. %b %Y'}` — the pattern goes in `format`), an empty or
non-text `format`, and a `format` that `strftime` rejects (Windows rejects an
unknown directive; glibc prints it literally, so that check only bites
there). Timestamps before 1970 are not portable either — Windows refuses them.

A target *named* in the `date` namespace is not special: `date:published: 01.
August 2020` is the text you wrote, verbatim. Only the source key `date`
evaluates anything.

### Modifiers

Every key of a value mapping that is neither the source key nor one of its
companions is a **modifier** — `description`, `width`, `height`, `scale`,
`top`, `left`, `bottom`, `right`, `image:poster`, the video playback
options (*Videos* above), the options of a listing (*Source code* above),
and free-form ones the template's child tags name. A modifier's value takes the same forms as a main
value (`description: {from: row1}`), but no modifiers of its own.

**Lengths** — `width`, `height`, `top`, `left`, `bottom`, `right` — need a
unit: `cm`, `mm`, `in` (or `inch`), `pt`. `width: 4` is an error, not four of
something implied. A unit suffix on any other value is just text.

**What a modifier carries.** A modifier whose name is a namespace of its own
— `image:poster`, `table:x`, `color` — carries a value of that kind. Every
other modifier carries **words**: `description: {file: caption.txt}` writes
what the file says, `description: {parfile: model.nv, parameter: Solver}`
the parameter, and so does a placeholder in a text block. A file that is not
there is named where the words would have stood.

## Quoting

YAML gives a few characters structural meaning inside an unquoted value. Put
the value in `'single quotes'` whenever it

- contains a colon followed by a space, or ends with a colon — `'From
  Typewriting to Variable Fonts:'`; unquoted, the text becomes a *key*;
- starts with `- ` (a list item), `? ` (a complex key), `#` (a comment), `&`
  (an anchor — the word is silently dropped), `*` (an alias), `!` (a tag),
  `|` or `>` (a block scalar), `%`, `@`, or a backtick;
- starts with `[` or `{` (a flow sequence or mapping), or contains a comma
  inside a flow mapping — `{color: 'rgb(255,0,0)'}` needs the quotes because
  the commas would split it;
- contains a tab;
- contains a quote: inside single quotes a single quote is written twice,
  `'it''s'`.

Every one of these is **refused with a message that names it** and shows the
value quoted, at the line it is on — except one. ` #` after a value starts a
comment, which is legal and common (`- head: 'Title'  # the main one`), so
`- title: Results #1` silently becomes `Results` and nothing can tell that
from a comment. Quote it: `'Results #1'`. (`Results#1`, without the space, is
fine.)

Leading-zero numbers are integers in YAML (`007` is `7`) — quote a part number
or an extension. House style: quote prose anyway; it makes the boundary of a
value visible and matches the Python the rest of the project is written in.

## Checking a document

`scripts/check_rdf.py report.yaml` reads a document the way Scriptum will and
prints what it refuses, with positions, and the warnings of one it accepts;
`--strict` counts a warning as a failure. `ReportDataFile.showFiles()` lists the
files a document names and which of them are missing, before any document
work begins.
