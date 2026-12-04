"""Parent-name matching that flags parent-named wholesale and retail companies (Appendix A.2).
parent_named(company, parent, freq) is the rule used in the paper; freq = word_frequency(all names in the records).
"""
import re, difflib, unicodedata
STOP=set('''SOLUTIONS CHEMICALS CHEMICAL PHARMACEUTICALS PHARMACEUTICAL PHARMA TECHNOLOGY TECHNOLOGIES TEKHNOLOGII ENGINEERING INZHINIRING EQUIPMENT PRODUCTS INDUSTRIES INDUSTRIAL INDUSTRY COMMUNICATIONS MEDICAL ENERGY ENERGIYA PETROLEUM SHIPPING LOGISTICS FOODS FOOD AUTO MOTOR MOTORS ELECTRIC ELECTRONICS SYSTEMS SISTEMY INTERNATIONAL GROUP LIMITED LIABILITY COMPANY LLC LTD LIMITED GMBH AG SA S A BV B V NV N V INC INK CORP CORPORATION CO KO KOMPANIYA HOLDING KHOLDING HOLDINGS INTERNATIONAL INTERNESHNL INTERNATSIONAL GROUP GRUPP SE SPA S P A SRL S R L SAS AB OY OYJ AS A S KG GESELLSCHAFT MIT BESCHRANKTER HAFTUNG OOO ZAO AO PAO OAO OBSHCHESTVO OGRANICHENNOI OTVETSTVENNOSTYU OTVETSTVENNNOSTYU AKTSIONERNOE ZAKRYTOE OTKRYTOE PUBLICHNOE JOINT STOCK THE AND END OF DE LA DER DIE VERWALTUNGS BETEILIGUNGS BETEILIGUNGEN PLC LLP LP SL SP Z O ZOO SRO S R O APS A S OU UAB SIA RUS RUSSIA RUSLAND RUSSLAND RUSSIAN RU VOSTOK EAST EUROPE EVROPA EURO TRADING TREIDING INVEST INVESTMENT INVESTMENTS INVESTMENTS ENTERPRISES ENTERPRAIZES MANAGEMENT SERVICES SERVIS TRADE TORGOVAYA TORGOVYI DOM TD FRANCE GERMANY ITALIA NEDERLAND NETHERLANDS JAPAN CHINA ASIA PACIFIC GLOBAL WORLD SYSTEMS MOSKVA MOSCOW SANKT PETERBURG CIS SNG KABUSHIKI KAISHA'''.split())
def translit(t):
    for a,b in [('SCH','SH'),('PH','F'),('TH','T'),('OO','U'),('EE','I'),('J','DZH'),('W','V'),('X','KS'),('Q','K'),('Y','I'),('CK','K'),('CE','TSE'),('CI','TSI'),('C','K'),('H','KH'),('KHKH','KH'),('SKH','SH'),('TSKH','CH'),('KKH','KH'),('Z','Z'),('LL','L'),('SS','S'),('TT','T'),('NN','N'),('MM','M'),('FF','F'),('PP','P'),('RR','R')]:
        t=t.replace(a,b)
    return t
def norm(t):
    t=t.replace('KH','H').replace('Y','I').replace('E','I').replace('TS','C').replace('DZH','J').replace('ZH','J')
    return re.sub(r'(.)\1',r'\1',t)
STOP2 = STOP | set('''KORPORATSIYA KORPORATSIIA SOVMESTNOE PREDPRIYATIE FIRMA MEZHDUNARODNAYA KOMMERCHESKAYA
OTVETSTVENNOST OTVETSTVENNOSTIU TOVARISHCHESTVO OBEDINENIE YUNAITED KOMPANI KOMPANIIA SIGLA LIMITID INKORPOREITED
ZAVOD KOMBINAT AGROKOMBINAT'''.split())

# ---------------------------------------------------------------- rule used in the paper (Appendix A.2)

# Legal forms, company descriptors and generic roots, in addition to STOP2. A word on this list is never treated as
# a distinctive part of a name.
LEGAL = set('''AKTIEBOLAGET AKTIESELSKAB AKTIENGESELLSCHAFT OTVETSTVENNOSTIU OTVETSTVENNOSTYU OTVETSTVENNOST DOPOLNITELNOI
SOVMESTNOE UNITARNOE RESPUBLIKANSKOE PREDPRIIATIE PREDPRIYATIE NAUCHNO PROIZVODSTVENNOE PROIZVODSTVENNO TORGOVOE MCHJ
SOCIETATE RASPUNDERE LIMITATA SPOLKA SPOTKA OGRANICZONA ODPOWIEDZIALNOSCIA SOCIETA RESPONSABILITA RESPONSABILITE LIMITEE
SOCIETE SOCIEDAD ANONIMA ANONIM SIRKETI SHIRKETI SANAYI SANAII TICARET TIDZHARET VE SABIEDRIBA IEROBEZOTU ATBILDIBU
MAHDUD MASULIYYATLI CAMIYYATI CHASTNAYA NEKOMMERCHESKAYA AKTSIONERNAYA AKTSIONERNOE OBSHCHESTVO OGRANICHENNOI
OTKRYTOE ZAKRYTOE PUBLICHNOE TOVARISHCHESTVO MEZHDUNARODNAYA KOMMERCHESKAYA KOMPANIYA KOMPANIIA KORPORATSIYA
GESELLSCHAFT BESCHRANKTER BESCHRAENKTER HAFTUNG MBH GMBH GES BETEILIGUNGSGESELLSCHAFT TRANS'''.split())
STOP3 = STOP2 | LEGAL
# Generic endings removed from a joined parent word (KAUKOINTERNATIONAL -> KAUKO).
SUFFIX = ['INTERNATIONAL', 'INTERNESHNL', 'HOLDING', 'KHOLDING', 'GROUP', 'GRUPP', 'TRADING', 'TRADE']
# English letter names in Russian transliteration, for names spelled out letter by letter (TTI -> TITIAI).
LETTER = dict(A='EI', B='BI', C='SI', D='DI', E='I', F='EF', G='DZHI', H='EICH', I='AI', J='DZHEI', K='KEI', L='EL',
              M='EM', N='EN', O='OU', P='PI', Q='KIU', R='AR', S='ES', T='TI', U='IU', V='VI', W='DABLIU', X='EKS',
              Y='UAI', Z='ZI')


def _prep(s):
    s = str(s).upper()
    for a, b in [('ß', 'SS'), ('ẞ', 'SS'), ('Æ', 'AE'), ('Œ', 'OE'), ('Ø', 'O'), ("'", ''), ('’', ''), ('`', '')]:
        s = s.replace(a, b)
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^A-Z0-9 ]', ' ', s)


def _tokens(s):
    """Distinctive words of a name, as (word, joined) pairs; runs of single letters are joined (E.T.C. -> ETC)."""
    out, run = [], ''
    for t in _prep(s).split():
        if len(t) == 1 and t.isalpha():
            run += t
            continue
        if len(run) >= 2:
            out.append((run, True))
        run = ''
        out.append((t, False))
    if len(run) >= 2:
        out.append((run, True))
    keep = []
    for t, j in out:
        if t in STOP3 or t.isdigit():
            continue
        if len(t) >= 2:
            keep.append((t, j))
    return keep


def _variants(t):
    v = {t, translit(t)}
    for alt in (re.sub(r'C(?=[EIY])', 'S', t), t.replace('CH', 'K')):
        v |= {alt, translit(alt)}
    return {norm(x) for x in v if len(norm(x)) >= 3}


def name_match_v3(company, parent):
    ctj = _tokens(company)
    ptj = _tokens(parent)
    if not ctj or not ptj:
        return False
    ct = [t for t, _ in ctj]
    pt = [t for t, _ in ptj]
    craw = set(ct)
    cpairs = [(x, norm(x)) for x in ct if len(x) >= 3]
    cn = [y for _, y in cpairs]
    joined = [cn[i] + cn[i + 1] for i in range(len(cn) - 1)]
    cs = ' '.join(cn)
    nospace = ''.join(ct)
    # Rule 1. A short parent word (two or three characters, or containing a digit) equals a whole company word.
    for t in pt:
        if (len(t) <= 3 or any(ch.isdigit() for ch in t)) and t in craw:
            return True
    # Rule 2. The first distinctive parent word of three or more letters (not a run of initials), also with a generic
    # ending removed, begins a company word, appears inside a company word or two joined company words (six or more
    # letters), or is at least 85 percent similar to a company word of four or more letters, in the spelling as
    # written or in Russian transliteration.
    first = [t for t, j in ptj if len(t) >= 3 and not j and not any(ch.isdigit() for ch in t)][:1]
    words = []
    for t in first:
        words.append(t)
        for s in SUFFIX:
            if t.endswith(s) and len(t) - len(s) >= 4:
                words.append(t[:-len(s)])
    for t in words:
        for c in _variants(t):
            if re.search(r'\b' + re.escape(c), cs) or c in joined:
                return True
            if len(c) >= 6 and any(c in x for x in cn + joined):
                return True
            for raw, x in cpairs:
                if len(raw) >= 4 and difflib.SequenceMatcher(None, x, c).ratio() >= 0.85:
                    return True
    # Rule 3. The initials of the parent's distinctive words (three or more letters, or two when the parent name has
    # two distinctive words) equal a whole company word, as written or in transliteration.
    letters = [t[0] for t in pt if t[0].isalpha()]
    tc = {translit(x) for x in craw}
    for k in range(len(letters), 1, -1):
        ini = ''.join(letters[:k])
        if len(ini) >= 3 or len(pt) == 2:
            if ini in craw or translit(ini) in tc:
                return True
    # Rule 4. A short parent word (two to four letters) is spelled out letter by letter in the company name.
    for t in pt:
        if 2 <= len(t) <= 4 and t.isalpha():
            spoken = ''.join(LETTER[ch] for ch in t)
            if len(spoken) >= 5 and spoken in nospace:
                return True
    return False


# ---------------------------------------------------------------- rules 5-7 (sound-alike and rare words)

RARE = 3  # a word is rare if it appears in no more than RARE distinct names in the records


def word_frequency(names):
    """Number of distinct names in which each word appears."""
    from collections import Counter
    names = {n for n in names if isinstance(n, str) and n}
    return Counter(w for n in names for w in set(_prep(n).split()))


def sound_key(w):
    """Letters pronounced alike are made equal (B/P, F/V/W, C/G/K/Q, D/T, S/Z), vowels, H, J and Y are dropped,
    and repeated letters are collapsed: VORAN and FORAN both give FRN."""
    w = w.upper()
    for a, b in [('SCH', 'S'), ('SH', 'S'), ('ZH', 'S'), ('KH', 'K'), ('CH', 'K'), ('PH', 'F'), ('TH', 'T'), ('CK', 'K'),
                 ('QU', 'K'), ('X', 'KS'), ('TS', 'S'), ('TZ', 'S'), ('DZ', 'S')]:
        w = w.replace(a, b)
    m = {**{c: 'B' for c in 'BP'}, **{c: 'F' for c in 'FVW'}, **{c: 'K' for c in 'CGKQ'}, **{c: 'T' for c in 'DT'},
         **{c: 'S' for c in 'SZ'}}
    out = ''
    for ch in w:
        if ch in 'AEIOUYHJ':
            continue
        k = m.get(ch, ch)
        if not out or out[-1] != k:
            out += k
    return out


def parent_named(company, parent, freq):
    """The rule used in the paper: rules 1-4 (name_match_v3) or rules 5-7."""
    if name_match_v3(company, parent):
        return True
    ptj = _tokens(parent)
    ct = [t for t, _ in _tokens(company)]
    if not ptj or not ct:
        return False
    pw = [t for t, j in ptj if not j and t.isalpha()]
    # Rule 5. The parent's first word (five or more letters, rare) sounds the same as a company word of five or more
    # letters.
    if pw and len(pw[0]) >= 5 and freq[pw[0]] <= RARE:
        k = sound_key(pw[0])
        if len(k) >= 3 and any(len(x) >= 5 and sound_key(x) == k for x in ct):
            return True
    # Rule 6. Two consecutive parent words sound the same as two consecutive company words.
    pa = [sound_key(t) for t, _ in ptj if t.isalpha()]
    ca = [sound_key(x) for x in ct if x.isalpha()]
    for i in range(len(pa) - 1):
        if len(pa[i]) >= 2 and len(pa[i + 1]) >= 2:
            for j in range(len(ca) - 1):
                if pa[i] == ca[j] and pa[i + 1] == ca[j + 1]:
                    return True
    # Rule 7. A later parent word (six or more letters, rare) is a whole word of the company name, as written or in
    # transliteration.
    cv = set()
    for x in ct:
        cv |= {x, translit(x), norm(x)}
    for t in pw[1:]:
        if len(t) >= 6 and freq[t] <= RARE and {t, translit(t), norm(t)} & cv:
            return True
    return False
