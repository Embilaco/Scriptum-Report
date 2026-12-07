#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M 
#

import csv, types

from .number_format import as_text, auto_spec, is_auto

class TableValue:
    """always use this class to open the table and provide its content

    manages all kind of tables
    
    - csv: csv type
    - ... further types to be defined

    .position.table:generic=file:somefile.csv

    """
    def __init__(self, filename, exists, settings):

        self.subtype = 'table'
        self.separator = settings.csvseparator
        # No default: a cell says what its file wrote unless a `format`
        # beside the file says how this table's numbers are written. The
        # `floatformat` setting used to land here, which is how every
        # table that said nothing wrote 0.3 as ' 0.3000' and a mass of
        # 4.0386641E-03 as ' 0.0040'.
        self.floatformat = None
        self.filename = filename
        self.exists = exists
        #self.data = []
        #self.cols=0
        #self.rows=0
        # add later:
        self.actions = {}
        self._parsed = False
    
    def applyActions(self, actions):
        self.actions = actions

    def __str__(self) -> str:
        return f'non existing file {self.filename!r}'

    def __repr__(self) -> str:
        return f"{self.filename!r} exists: {self.exists} ({self.subtype})"

    @property
    def content(self):
        if not self._parsed:
            self._raw_content = Table(self, self.actions, dataSource='CSV')
            self._parsed = True
        return self._raw_content
        
    def fill(self, element):
        # fill exactly one table in time
        element.fillTable(self)

class Table: 
    """wrapper for all the table types below but used as a type elsewhere
    
    
    """
    def __init__(self, object: TableValue, actions: dict = {}, dataSource: str = 'CSV'):
        if dataSource == 'CSV':
            _raw_content = CSVTable(object, actions)
        else:
            _raw_content = types.ClassType('UnknownTable')
            _raw_content.caption = 'unknown/not implemented TableType'
            _raw_content.data = []
            _raw_content.rows = 0
            _raw_content.cols = 0

        self.exists = object.exists
        self.filename = object.filename
        self.caption = _raw_content.caption
        self.rows = _raw_content.rows
        self.cols = _raw_content.cols
        self.data = _raw_content.data

class CSVTable:
    """try to read a CSV-file
    if in actions a "readfrom" is found it is read from this file
    and replaced by a "insert" and the content

    @row can be used with 'description' only for now

    otherwise
    ignore blank lines and lines starting with a hash #
    fill missing values by setting count of columns to the largest value

    an empty cell -- written empty, or missing from a short row -- reads as
    a single blank ' ', so the fill overwrites whatever sample text a
    template's table carries there instead of letting it show through
    (decided 2026-08-25)
    """
    def __init__(self, obj: TableValue, actions: dict):
        self.cols =0
        self.rows = 0
        self.data = []
        self.caption = None
        if obj.exists:
            data = []
            try:
                with open(obj.filename, 'r', encoding='utf-8') as f:
                    for row in csv.reader(f, delimiter=obj.separator):
                        data += [[v.strip() for v in row]] # clean it
            except Exception as e:
                data = [[f'Cannot read csv file {obj.filename!r}']]
            
            desc = ''
            #print(actions, 'description' in actions, actions.keys())
            if 'description' in actions:
                v = actions['description']
                if v.type == 'readfrom':
                    # rowx
                    v = v.object
                    if v.startswith('row'):
                        i = int(v.replace('row',''))-1 # zero based correction
                        try:
                            desc = data[i][0]
                            del data[i]
                        except:
                            desc = f'cannot extract description from {v}'
                else:
                    # whatever else carries words: a literal, a text file,
                    # a parameter, a date. Only a literal was read here, and
                    # every other caption was written as nothing.
                    desc = v.words()
                actions['description'] = desc
            self.rows = len(data)
            self.cols = max([ len(r) for r in data ])

            # refill if there is any row shorter than max (it used to append
            # a single '' however short the row was, which left cells beyond
            # it unwritten -- and template sample text showing through)
            for r in data:
                if len(r) < self.cols:
                    r += [''] * (self.cols - len(r))

            # Typed first, written after. `auto` chooses a column's spec
            # from that column, so no cell of it can be written before every
            # cell has been read -- which is also why this is the one place a
            # format is applied to more than one number at a time.
            typed = []
            for r in data:
                row = []
                for v in r:
                    if v == '':
                        # an empty cell reads as a blank so the fill really
                        # overwrites the template's cell
                        row += [' ']
                        continue
                    try:
                        row += [int(v)]
                        continue
                    except (TypeError, ValueError):
                        pass
                    try:
                        row += [float(v)]
                    except (TypeError, ValueError):
                        row += [v]          # no number at all; it stays text
                typed += [row]

            specs = _columnSpecs(typed, self.cols, obj.floatformat)
            self.data = [
                [_cellText(v, src[i], specs[i])
                 for i, v in enumerate(row)]
                for row, src in zip(typed, data)
            ]
            if desc:
                self.caption = desc
            


def _cellText(value, written, spec):
    """What one cell says: the number formatted, or the file's own text.

    A cell that is no float is what the reader made of it -- an int, text,
    or the blank an empty cell reads as. A float is written with the
    column's spec where the document asked for one, and otherwise exactly
    as the file wrote it: 4.0386641E-03 stays those digits, where the
    `floatformat` default made it ' 0.0040' and str(float) would make it
    0.0040386641.
    """
    if not isinstance(value, float):
        return value
    if spec:
        return as_text(value, spec)
    return written


def _columnSpecs(rows, cols, spec):
    """One format spec per column.

    The document's own spec for every column, unless it says ``auto`` -- then
    each column answers for itself, from the numbers standing in it. Per
    column and not per table, because the columns of a result table are
    different quantities: a mass, a count, a percentage. An int is left alone
    here as everywhere, so only the floats of a column decide its spec.
    """
    if not is_auto(spec):
        return [spec] * cols
    return [auto_spec([row[i] for row in rows
                       if i < len(row) and isinstance(row[i], float)])
            for i in range(cols)]
