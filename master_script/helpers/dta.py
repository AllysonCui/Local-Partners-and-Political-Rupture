"""Write pandas frames as Stata 18 .dta files for the estimation do-files."""
import re
import numpy as np
import pandas as pd


def save_dta(frame, path, columns=None):
    d = frame.copy() if columns is None else frame[columns].copy()
    names = {}
    for c in d.columns:
        n = str(c)
        if re.fullmatch(r'\d+', n):
            n = 'y' + n
        n = re.sub(r'[^A-Za-z0-9_]', '_', n)[:32]
        names[c] = n
    assert len(set(names.values())) == len(names), names
    d = d.rename(columns=names)
    strl = []
    for c in d.columns:
        s = d[c]
        if s.dtype == bool:
            d[c] = s.astype('int8')
        elif str(s.dtype) == 'boolean':
            d[c] = s.astype('float')
        elif s.dtype == object or str(s.dtype) in ('string', 'category'):
            if s.map(lambda v: isinstance(v, (bool, np.bool_))).any():
                d[c] = s.map({True: 1, False: 0}).astype('float')
            else:
                d[c] = s.astype(object).where(s.notna(), '').astype(str)
                if d[c].str.len().max() > 2000:
                    strl.append(c)
        elif str(s.dtype).startswith('Int'):
            d[c] = s.astype('float')
    d.to_stata(path, write_index=False, version=118, convert_strl=strl)
