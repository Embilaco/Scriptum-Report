#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

from datetime import datetime

from .number_format import as_text


class NameValue:
    """from task.value to content used in elements etc.

    take a task to extract content and hold it

    written in the document as
    - position: {parfile: somefile.nv, parameter: parameter to look for}
    file somefile.nv
    parameter to look for:value

    we are interested in the "value" to be extracted and used at position

    What "empty" means here -- four cases, none of which stops the run:

    - a parameter the file holds with nothing after the separator
      (``Comment:``) is **found, and empty**: the fill writes ``''`` and a
      condition sees it as there (``exists: yes``). The blanks around a
      value are taken off, so a value of blanks is empty too;
    - a parameter name the file does not hold writes ``Not found: 'Name'``;
    - a ``parameter:`` that is empty or only blanks names nothing -- names
      are compared lowercased and without spaces, so it is ``''`` -- and is
      not found either, even if the file has a line without a name;
    - a file that is not there writes ``file '...' not found``.
    """

    def __init__(self, filename, exists, settings, parname, format=None):
        self.subtype = "parameterfile"
        self.filename = filename
        self.exists = exists
        self.parameter = str(parname)
        self.separator = settings.nvseparator
        self.datetimeformat = settings.datetimeformat
        # How THIS parameter is written, from the `format` beside it, or
        # None to say it as the file said it. The `floatformat` setting is
        # deliberately not read here: it says how a float the document
        # itself carries is written, while one parameter file carries a
        # mass, a count and a wall-clock time, which no single spec suits
        # -- its old default made 4.0386641E-03 into ' 0.0040'. The slot
        # this replaces held that setting and was never read by anything.
        self.numberformat = format
        self._parsed = False

    @property
    def content(self):
        # A file that is not there says so, in the words `Value.words()` and
        # the Word fill already use for it: the run goes on and the document
        # carries the reason where the value stood, the way a missing text
        # file or video does. Reading a reader built for a missing file
        # raised instead -- AttributeError: no attribute 'parsed' -- which
        # ended the whole run where a value's content is read straight (the
        # pptx marker route) and, where `Value.load()` reads it, quietly
        # wrote nothing: load() asks hasattr(object, 'content') first, and a
        # raising property answers that with False.
        if not self.exists:
            return f"file {self.filename!r} not found"
        if not self._parsed:
            self._raw_content = NameValueReader(self)
            self._parsed = True
        # print(self.parameter, str(self._raw_content))
        key = self._key
        notfound = f"Not found: {self.parameter!r}"
        # an empty name names nothing, not a nameless line of the file
        found = self._raw_content.parsed.get(key, notfound) if key else notfound
        if isinstance(found, (int, float)):
            # the reader types what it reads, so a format can be applied
            # to what came out a number
            if self.numberformat:
                return as_text(found, self.numberformat)
            # and with none asked for, the file's own text is what the
            # document says: the precision the file's author meant,
            # neither reformatted nor rewritten by Python
            return self._raw_content.written.get(key, found)
        # a parameter that reads as text -- a name, a timestamp already
        # rendered with datetimeformat, 'n/a' -- stays as it is
        return found

    def lookup(self):
        """``(state, text)`` -- the parameter as a condition reads it.

        ``state`` is ``'found'``, ``'nofile'`` or ``'noparameter'``, and
        ``text`` what **the file wrote** for it, or ``None``. A condition
        (``_if_``, docs/rdf.md) cannot use :attr:`content` for either half:
        a file or a parameter that is not there comes back from it as a
        sentence, which a comparison would take for a value -- quietly
        false under ``is``, quietly true under ``isnot`` -- and a run of 9,
        10 or 13 digits comes back as a date written with
        ``datetimeformat``, so whether a count is greater than a number
        would depend on a format setting. The file's own text has neither
        problem.
        """
        if not self.exists:
            return "nofile", None
        if not self._parsed:
            self._raw_content = NameValueReader(self)
            self._parsed = True
        reader = self._raw_content
        key = self._key
        if not key:  # an empty name names nothing (see the class docstring)
            return "noparameter", None
        # the reader renames some keys (parseJobDiagnostics); `written` is
        # kept under the name the parsed value answers to
        key = reader.full_to_parsed.get(key, key)
        if key not in reader.written:
            return "noparameter", None
        return "found", reader.written[key]

    @property
    def _key(self) -> str:
        """The name as the file's keys are compared: lowercased, no spaces."""
        return self.parameter.lower().replace(" ", "")

    def missing(self) -> str:
        """What the run says about a parameter file that is not there.

        The note in the document names the file; this names the parameter
        that wanted it, which is what points at the entry to correct. The
        back ends print it: nothing in ``rdf`` writes to the console.
        """
        return (
            f"parameter {self.parameter!r} wants {self.filename!r}, which is not there"
        )

    def __repr__(self) -> str:
        # a debug view (task repr, ReportDataFile.inspect()): one line, the
        # same for every parameter, an empty one included -- it returned
        # None for that, and repr() raised TypeError
        return (
            f"{self.filename!r} exists: {self.exists} ({self.subtype}) - "
            f"parameter to look for: {self.parameter!r}"
        )

    def __str__(self):
        # return the requested parameter
        try:
            return str(self.content)
        except Exception:
            return f"no parameter requested from {self.filename!r}"

    # def getValue(self, name):
    #     if self.content:
    #         return self.content[name]
    #     else:
    #         return 'not parsed: %r'%self.filename


class NameValueReader:
    """store and handle full file content
    usually not used directly but in tests

    class to manage files with name:value content"""

    def __init__(self, nvobject):
        self.filename = nvobject.filename
        self.timeformat = nvobject.datetimeformat

        if nvobject.exists:
            self.exists = True
            self.raw_content = _readRawNVfile(self.filename, nvobject.separator)
            self.names = dict(
                [
                    (name.replace(" ", "").lower(), name)
                    for name, value in self.raw_content
                ]
            )
            self.unparsed = dict(
                [
                    (name.replace(" ", "").lower(), value)
                    for name, value in self.raw_content
                ]
            )
            self.parsed = {}
            self.full_to_parsed = dict([(k, k) for k in self.unparsed.keys()])

            self.parseCommon()

            self.parseTimes()

            self.parseJobDiagnostics()

            self.parseRest()

            # What the file wrote, under the key its parsed value answers
            # to -- parseJobDiagnostics renames some, and full_to_parsed
            # holds that mapping. A number is said from here unless the
            # document asked for a format, because what the reader typed
            # is not what the file said: 4.0386641E-03 came back out as
            # 0.0040386641, eleven digits of a measurement nobody asked
            # that precision of.
            self.written = {
                self.full_to_parsed.get(key, key): value
                for key, value in (
                    (name.replace(" ", "").lower(), value)
                    for name, value in self.raw_content
                )
            }
        else:
            # Nothing is in a file that is not there -- but a whole reader
            # all the same. Setting only the flag left an object whose first
            # read raised AttributeError, and it is read once per parameter
            # the document asks that file for.
            self.exists = False
            self.raw_content = []
            self.names = {}
            self.unparsed = {}
            self.parsed = {}
            self.full_to_parsed = {}
            self.written = {}

    def parseTimes(self):
        del_keys = []
        for key, value in self.unparsed.items():
            tv = strToTime(value)
            if tv:
                self.parsed[key] = tv.strftime(self.timeformat)
                del_keys += [key]
        for key in del_keys:
            del self.unparsed[key]

    def parseCommon(self):
        """parse common identifiers"""
        ids = ["title", "name", "createdfrom", "revision", "description"]
        del_keys = []
        for key, value in self.unparsed.items():
            for element in ids:
                if key.startswith(element) or key.endswith(element):
                    self.parsed[key] = value
                    del_keys += [key]
        for key in del_keys:
            del self.unparsed[key]

    def parseJobDiagnostics(self):
        """parse special identifiers
        maybe user removed 'jobdiagnosticssummary'?
        however: we remove it here"""
        del_keys = []
        for key, value in self.unparsed.items():
            nkey = key.replace("_jobdiagnosticsummary_1", "")
            if key.startswith("numberof"):
                cast = int
            elif key.startswith("wallclocktime"):
                cast = float
            else:
                continue
            # a value the cast cannot read -- 'n/a', '10 s' -- stays the text
            # it is. Raising here ends the run for every parameter of the
            # file, since the reader is built once for all of them.
            try:
                self.parsed[nkey] = cast(value)
            except ValueError:
                self.parsed[nkey] = value
            self.full_to_parsed[key] = nkey
            del_keys += [key]

        for key in del_keys:
            del self.unparsed[key]

    def parseRest(self):
        """parse all remaining and do what you can"""
        del_keys = []
        for key, value in self.unparsed.items():
            try:
                value = int(value)
            except (ValueError, TypeError):
                try:
                    value = float(value)
                except (ValueError, TypeError):
                    if v := strToTime(value):
                        value = v.strftime(self.timeformat)
                    else:
                        pass
            self.parsed[key] = value
            self.full_to_parsed[key] = key
            del_keys += [key]

        for key in del_keys:
            del self.unparsed[key]

    def __getitem__(self, key):

        if not self.exists:
            return f"file does not exist {self.filename!r}"
        else:
            lkey = key.replace(" ", "").lower()
            try:
                nkey = self.full_to_parsed[lkey]
                return self.parsed[nkey]
            except KeyError:
                try:
                    return self.parsed[lkey]
                except KeyError:
                    try:
                        return self.unparsed[lkey]
                    except Exception:
                        # always return something meaningful, exceptions are hard to
                        # catch in a process
                        return f"KeyError in file {self.filename!r} - {key}"

    def bracket(self, condensed=True, all=True):
        """put everything in brackets, keep condensed/lowered keys
        this makes sense only in case that parameter names and ppt-template match 1:1
        which isn't the case"""

        result = {}
        for key, value in self.parsed.items():
            if not condensed:
                key = self.names[key]
            result[f"<{key}>"] = value
        if all:  # add the rest as well
            for key, value in self.unparsed.items():
                if not condensed:
                    key = self.names[key]
                result[f"<{key}>"] = value
        return result

    def translate(self, how={}):
        """translate parsed parameters with the dictionary 'how'"""
        result = {}
        # do that for all and for the condensed names only
        for key, nkey in how.items():
            value = self.parsed.get(key, self.unparsed.get(key, None))
            if value:
                result[nkey] = value
        return result

    def __str__(self):
        r = []
        for n, v in self.parsed.items():
            r += [f" {n} = {v} {type(v)}"]
        return "\n".join(r)


def _readRawNVfile(filename, separator=":", ticks="'"):
    """read and 'normalize' content, the file parser adapter is a...
    no empty lines or comments but in multiline strings!
    #par:1

    other:2
    #foo:'bar'

    @TODO: how to handle this case:
    str2[0]=hallo
    str2[1]=welt
    str1=hallo
    Int2[0]=1
    Int2[1]=5
    Int1=42
    Real2[0]=1.0
    Real2[1]=43.2
    Real2[2]=42.0
    Real2[3]=-5.7
    Real2[4]=4.1
    real1=0.0
    multi[0,0]=1.0
    multi[0,1]=4.4
    multi[0,2]=4.0
    multi[1,0]=1.9
    multi[1,1]=2.0
    multi[1,2]=2.2
    """
    lines = open(filename, "r", encoding="utf-8").readlines()
    newlines = []
    openline = False
    assembledvalue = ""
    k = ""
    for line in lines:
        line = line.rstrip("\n")
        # print(openline, separator in line)
        if not openline and separator in line:
            # start of a value or...
            if line.startswith("#") or "[" in line or not line.strip():
                # ignore for now comment lines and array values
                continue
            k, v = line.split(separator, 1)
            # the blanks around a value are layout, not content: `Title: Hello`
            # is 'Hello'. Stripped before the quote test, so `Name: 'abc'` is
            # a quoted value and not the opening of a multi-line one, which
            # took every following line of the file into it
            v = v.strip()
            if v.count(ticks) == 0 or (v.startswith(ticks) and v.endswith(ticks)):
                # normal string behavior or in any other case (hopefully)
                newlines.append((k, v))
            else:  # v.count(ticks) == 1:
                openline = True
                assembledvalue = v
        elif openline:
            if line.endswith(ticks):
                assembledvalue += "\n" + line
                newlines.append((k, assembledvalue[1:-1]))
                assembledvalue = ""
                openline = False
            else:
                assembledvalue += "\n" + line

    if not newlines:
        print(f"{filename} is empty or does not contain separator '{separator}'")
    return newlines


def strToTime(timestamp):
    """Try to convert ``timestamp`` to a :class:`datetime.datetime`.

    tries to extract a datetime from 1566995546000 or 1566995546 values"""

    multipliers = {9: 1, 10: 1, 13: 1 / 1000}

    if timestamp is None:
        return None

    timestamp = str(timestamp).strip()
    mul = multipliers.get(len(timestamp))
    if mul is None:
        return None

    try:
        ts = int(timestamp) * mul
        return datetime.fromtimestamp(ts)
    except (TypeError, ValueError, OverflowError):
        return None
