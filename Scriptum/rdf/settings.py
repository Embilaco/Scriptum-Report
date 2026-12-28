#
# part of:
#   S C R I P T U M
#
class SETTINGS:
    """store all current settings for every current report document"""

    version = 0
    # strftime patterns, see: https://docs.python.org/3/library/datetime.html
    # ISO 8601 by default: unambiguous, sortable, and the same in every
    # process. The C library's locale forms '%x' / '%c' were the defaults
    # before 2026-08-23; they render '08/23/26' / 'Sun Aug 23 14:05:09 2026' in
    # a plain Python process and follow the process locale the moment a host
    # calls setlocale(), so the same document read differently in a notebook
    # and on the command line. Both remain available as explicit settings.
    dateformat = "%Y-%m-%d"
    datetimeformat = "%Y-%m-%d %H:%M:%S"
    datadir = "."  # for almost all and global data, files etc.
    nvseparator = ":"  # new in version 2
    csvseparator = ";"  # new in version 3
    # Six significant digits, no width: how a float the DOCUMENT itself
    # carries is written -- a float literal of a fill. '7.4f' until
    # 2026-12-07, which wrote 1.5 as ' 1.5000', leading space included,
    # and 4.0386641E-03 as ' 0.0040', four significant digits gone. A
    # number read out of a FILE is no longer written with this at all: a
    # CSV cell and a parameter keep the text their file wrote unless a
    # `format` beside the value says otherwise. Writing 7.4f here again
    # gets the old look for the document's own floats.
    floatformat = ".6g"  # new in version 3
    documenttitle = "Autoreport"  # new in version 3
    documenttype = None  # new and important in version 3
    # How a text from a file is fitted into its box (`fit:` in _scriptum_):
    # the keys given, validated; the back end fills in the rest by its
    # documenttype. None = every default.
    fit = None
    # allowed keys
    allowed = (
        "version",
        "dateformat",
        "datetimeformat",
        "datadir",
        "nvseparator",
        "csvseparator",
        "floatformat",
        "documenttitle",
        "fit",
    )

    def __init__(self, settings=None):
        if settings:
            self.version = settings.version
            self.dateformat = settings.dateformat
            self.datetimeformat = settings.datetimeformat
            self.datadir = settings.datadir
            self.nvseparator = settings.nvseparator
            self.csvseparator = settings.csvseparator
            self.floatformat = settings.floatformat
            self.documenttitle = settings.documenttitle
            self.documenttype = settings.documenttype
            self.fit = dict(settings.fit) if settings.fit else None
        else:
            pass  # keep the default

    def __repr__(self):
        r = {}
        for k in self.allowed:
            r[k] = self.__getattribute__(k)
        return str(r)
