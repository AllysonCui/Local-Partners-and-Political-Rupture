import pandas as pd
import numpy as np

def bounds(frame, prefix, text, numeric):
    n=pd.to_numeric(frame[numeric],errors='coerce')
    t=frame[text].str.strip().str.upper()
    lo=n.copy();hi=n.copy()
    approx=t.str.startswith('+/-')|t.str.startswith('±')
    lo.loc[t.eq('NG')|t.str.startswith('<')|approx]=0
    hi.loc[t.eq('NG')]=.01
    hi.loc[t.isin(['WO','MO','CQP1','CQ+1'])|t.str.startswith('>')|approx]=100
    lo.loc[~lo.between(0,100)]=np.nan;hi.loc[~hi.between(0,100)]=np.nan
    frame[prefix+'lo']=lo;frame[prefix+'hi']=hi
