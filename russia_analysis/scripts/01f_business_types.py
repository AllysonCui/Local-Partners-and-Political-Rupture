"""Kinds of business and legal form for the corporate companies. Parent-named wholesale and retail companies follow
parent_named() in master_script/helpers/name_match.py (Appendix A.2). Also scores the rule against the manual review
of 400 company names (processed/name_validation_fresh_400_private.csv) and writes tables/name_validation.csv."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
from pathlib import Path
import re
import sys
import pandas as pd

R = Path(__file__).resolve().parents[1]
from name_match import parent_named, word_frequency
from dta import save_dta

r = pd.read_csv(R / 'processed/company_roster_private.csv', low_memory=False)
# how many distinct company and parent names in the records contain each word (rules 5 and 7)
FREQ = word_frequency(pd.concat([r.company_name, r.parent_name]))
r = r[r.population.eq('corporate')].copy()

def btype(row):
    n = row.nace2
    if pd.isna(n):
        return 'unknown'
    n = int(n)
    if 1 <= n <= 33 or n == 35:
        return 'producing'
    if 45 <= n <= 47:
        return 'brand_sales' if parent_named(row.company_name, row.parent_name, FREQ) else 'other_trade'
    return 'services'

LLC = re.compile(r'LIMITED LIABILITY|\bLLC\b|\bOOO\b|\bGMBH\b|BESCHR|OGRANICHENNOI|\bLTD\b|\bL\.L\.C\b|S\.R\.L|\bSRL\b|SOCIETE A RESPONSABILITE')
JSC = re.compile(r'JOINT[- ]STOCK|\bJSC\b|\bZAO\b|\bPAO\b|\bOAO\b|\bAO\b|AKTSIONERNOE|AKTIENGESELL|\bPJSC\b|CLOSED CORPORATION|STOCK COMPANY|\bCJSC\b|\bOJSC\b')

def form(name):
    s = str(name).upper()
    if JSC.search(s):
        return 'JSC'
    if LLC.search(s):
        return 'LLC'
    return 'unstated'

r['btype'] = r.apply(btype, axis=1)
r['producing'] = r.btype.eq('producing').astype(int)
r['brand_sales'] = r.btype.eq('brand_sales').astype(int)
r['legal_form'] = r.company_name.map(form)
r['russian_uo'] = r.parent_guo_country21.eq('RU').astype(int)
r['unfriendly'] = r.unfriendly.fillna(0).astype(int)
trade = pd.to_numeric(r.nace2, errors='coerce').between(45, 47)
r['nace4'] = r.nace.astype(str).str.replace(r'\D', '', regex=True).str[:4].where(r.nace.notna())
out = r[['bvd', 'nace2', 'btype', 'producing', 'brand_sales', 'legal_form', 'russian_uo', 'unfriendly']]
out.to_csv(R / 'processed/business_types.csv', index=False)
save_dta(r, R / 'processed/business_types.dta', ['bvd', 'btype', 'legal_form', 'russian_uo', 'unfriendly', 'nace4'])
cmp_ = r[r.comparison.ne('Outside primary contrast')]
print(pd.crosstab(cmp_.btype, cmp_.comparison, margins=True))

# Manual review (Table A2): 200 companies drawn at random from each group of the rule.
a = pd.read_csv(R / 'processed/name_validation_fresh_400_private.csv')
a['rule'] = [parent_named(c, p, FREQ) for c, p in zip(a.company_name, a.parent_name)]
assert a.rule.eq(a.classification_group.eq('Parent-named')).all()
a['manual'] = a.judgment.map({'Yes': 'contains parent name', 'No': 'does not'})
assert a.manual.notna().all()
v = pd.crosstab(a.rule.map({True: 'parent-named', False: 'other wholesale and retail'}), a.manual).reset_index()
t = cmp_[pd.to_numeric(cmp_.nace2, errors='coerce').between(45, 47)]
v['group_size'] = v.rule.map(t.btype.map({'brand_sales': 'parent-named', 'other_trade': 'other wholesale and retail'}).value_counts())
v.to_csv(R / 'tables/name_validation.csv', index=False)
print(v)
