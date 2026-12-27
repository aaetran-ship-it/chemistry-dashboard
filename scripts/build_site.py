"""Build site/data.json for the interactive dashboard from data/."""
import json, os, sys, collections, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from members import M
DATA = os.path.join(HERE, '..', 'data'); RAW = os.path.join(DATA, 'raw'); SITE = os.path.join(HERE, '..', 'site')
Q = json.load(open(os.path.join(DATA, 'quartiles.json')))
P = json.load(open(os.path.join(DATA, 'patents.json')))
P0 = json.load(open(os.path.join(DATA, 'patents_pre2016.json')))

import rules
CR = json.load(open(os.path.join(DATA, 'crossref_dates.json'))) if os.path.exists(os.path.join(DATA, 'crossref_dates.json')) else {}
QM = json.load(open(os.path.join(DATA, 'quartiles_manual.json')))
for k, v in list(QM.items()):
    if isinstance(v, dict) and '_same_as' in v: QM[k] = QM[v['_same_as']]
FIRST, LAST = 2007, rules.THIS_YEAR + 1  # next year: papers already placed in its issues

def quart(issns, year):
    for k in issns:
        k = (k or '').replace('-', '').upper()
        if k in QM:  # hand-checked yearly values: exact year only
            return QM[k].get(str(year), '')
    return rules.quartile(issns, year, Q)


# Research areas, assigned from keywords in the title. A paper can sit in more than one area.
import re
TOPICS = [
    ('sens', r'sensor|sensing|detection|detecting|biosens|determination of'),
    ('photo', r'photocatal|photodegrad|degradation of|\bdyes?\b|methylene blue|rhodamine|organic pollutant'),
    ('energy', r'supercapacit|capacitor|batter|cathode|anode|zinc-ion|zinc ion|lithium|sodium-ion|energy storage|hydrogen evolution|oxygen evolution|water splitting|electrocatal|fuel cell|\bher\b|\boer\b'),
    ('solar', r'solar cell|photovoltaic|perovskite|dye-sensiti'),
    ('env', r'adsor|removal|wastewater|heavy metal|water treatment|remediation|pollution|corrosion'),
    ('bio', r'antibacter|antimicrob|anticancer|cytotox|\bdrugs?\b|antioxidant|wound|biomedical|cancer|antifung|biological activit|enzyme|tumou?r'),
    ('poly', r'polymer|polyanil|hydrogel|membrane|chitosan|cellulose|polyvinyl|\bpva\b'),
    ('comp', r'\bdft\b|density functional|computational|theoretical|docking|molecular dynamics|first-principles|first principles'),
    ('synth', r'schiff|heterocycl|derivative|ligand|complexes|organic synthesis|synthesis of novel|\\bcatalys|\\bcatalytic|\\bnanocatal|syntheses'),
    ('green', r'green synth|plant extract|leaf extract|biogenic|eco-friendly|sustainab|green route'),
    ('nano', r'nanopart|nanocompos|nanostruct|nanorod|nanosheet|nanowire|quantum dot|graphene|mxene|nanomaterial|nanoflower|nanocub'),
    ('opt', r'luminesc|optical|optoelectron|\bglass|thin film|dielectric|magnetic|phosphor'),
]
def topics(title):
    t = title.lower()
    return [k for k, rx in TOPICS if re.search(rx, t)]

def najran(w, ids):
    # the member's own authorship lists Najran University (extra works: any author does)
    aus = [a for a in w['authorships'] if any((a['author'].get('id') or '').endswith(i) for i in ids)] if '_members' not in w else w['authorships']
    inst = [i.get('display_name') or '' for a in aus for i in a.get('institutions') or []]
    if any('Najran' in x for x in inst): return 1
    return 0 if inst else None  # None: OpenAlex lists no affiliation for the member

def international(w):
    cs = {c for au in w['authorships'] for c in (au.get('countries') or [])}
    return bool(cs - {'SA'})

def h(c):
    c = sorted(c, reverse=True); return sum(1 for i, v in enumerate(c) if v >= i + 1)

papers = {}; by_member = collections.defaultdict(set)
EXTRA = json.load(open(os.path.join(RAW, 'extra.json'))) if os.path.exists(os.path.join(RAW, 'extra.json')) else []
def works_of(name, ids):
    for aid in ids:
        f = os.path.join(DATA, 'raw', f'{aid}.json')
        if os.path.exists(f): yield from json.load(open(f))
    for w in EXTRA:  # confirmed papers that OpenAlex has not linked to the member's profile yet
        if name in w.get('_members', []): yield w
skipped = collections.Counter()
for rank, name, ids in M:
    for w in works_of(name, ids):
            if not rules.counts(w): skipped[w.get('type')] += 1; continue
            yr = rules.issue_year(w, CR)
            if not yr or yr < FIRST or yr > LAST: continue
            if w['id'] not in papers:
                src = (w.get('primary_location') or {}).get('source') or {}
                papers[w['id']] = dict(t=w.get('title') or '', y=yr, j=src.get('display_name') or '',
                    q=quart([src.get('issn_l')] + (src.get('issn') or []), yr), c=w['cited_by_count'],
                    d=(w.get('doi') or '').replace('https://doi.org/', ''), m=[],
                    a=[au['author'].get('display_name') or '' for au in w['authorships'][:8]], n=len(w['authorships']),
                    oa=bool((w.get('primary_location') or {}).get('is_oa')), tp=w.get('type') or '',
                    i=international(w), g=topics(w.get('title') or ''), nj=None)
            f = najran(w, ids)
            if f is not None and papers[w['id']]['nj'] != 1: papers[w['id']]['nj'] = f
            by_member[name].add(w['id'])
ids = list(papers); idx = {k: i for i, k in enumerate(ids)}
for name, s in by_member.items():
    for k in s: papers[k]['m'].append(name)
plist = [papers[k] for k in ids]
# Only papers in journals with a SCImago quartile are shown; the rest are kept in data/ so they can be restored
RANKED = {'Q1', 'Q2', 'Q3', 'Q4'}
unr = [p for p in plist if p['q'] not in RANKED]
json.dump(sorted(({'y': p['y'], 'j': p['j'], 't': p['t'], 'd': p['d'], 'm': p['m']} for p in unr), key=lambda p: (p['j'], p['y'])),
          open(os.path.join(DATA, 'papers_unranked.json'), 'w'), ensure_ascii=False, indent=0)
plist = [p for p in plist if p['q'] in RANKED]
keep = {id(p) for p in plist}
for name in list(by_member):
    by_member[name] = {k for k in by_member[name] if id(papers[k]) in keep}
pc = collections.Counter(m for p in P for m in p['members'])
# Members whose publication matching is still awaiting the department's confirmation
VERIFY = {'عائدة يوسف عبد الرحمن محمد حبيب', 'احمد عبدالباقي ابراهيم محمد', 'مصطفى أحمد رزق جاب الله'}
# English name: the spelling the member uses most on their own publications
EN_FIX = {'عزة عطية محمد عطية': 'Azza Attia'}
def en_name(name, aids):
    if name in EN_FIX: return EN_FIX[name]
    c = collections.Counter()
    for a in aids:
        f = os.path.join(RAW, a + '.json')
        if not os.path.exists(f): continue
        for w in json.load(open(f)):
            for au in w['authorships']:
                if (au['author'].get('id') or '').endswith(a): c[au['author']['display_name']] += 1
    return c.most_common(1)[0][0] if c else ''
GS = json.load(open(os.path.join(DATA, 'scholar.json')))
members = []
for rank, name, aids in M:
    ps = [papers[k] for k in by_member.get(name, [])]
    qc = collections.Counter(p['q'] for p in ps)
    members.append(dict(name=name, rank=rank, pubs=len(ps), cites=sum(p['c'] for p in ps), h=h([p['c'] for p in ps]),
        q1=qc['Q1'], q2=qc['Q2'], patents=pc.get(name, 0), verify=name in VERIFY, en=en_name(name, aids), gs=GS.get(name, '')))
out = dict(updated=datetime.date.today().isoformat(), papers=plist, reviews=json.load(open(os.path.join(DATA, 'peer_reviews.json'))), unranked=len(unr), members=members, patents=P, patents_pre=P0)
os.makedirs(SITE, exist_ok=True)
json.dump(out, open(os.path.join(SITE, 'data.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(plist), 'papers', len(members), 'members', 'skipped', dict(skipped))
