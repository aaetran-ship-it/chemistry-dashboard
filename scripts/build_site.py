"""Build site/data.json for the interactive dashboard from data/."""
import json, os, sys, collections, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from members import M
DATA = os.path.join(HERE, '..', 'data'); RAW = os.path.join(DATA, 'raw'); SITE = os.path.join(HERE, '..', 'site')
Q = json.load(open(os.path.join(DATA, 'quartiles.json')))
P = json.load(open(os.path.join(DATA, 'patents.json')))
P0 = json.load(open(os.path.join(DATA, 'patents_pre2016.json')))

def quart(issns, year):
    for k in issns:
        k = (k or '').replace('-', '').upper()
        if k in Q:
            ys = Q[k]; y = min(max(year, min(map(int, ys))), max(map(int, ys)))
            return ys.get(str(y), '')
    return ''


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

def international(w):
    cs = {c for au in w['authorships'] for c in (au.get('countries') or [])}
    return bool(cs - {'SA'})

def h(c):
    c = sorted(c, reverse=True); return sum(1 for i, v in enumerate(c) if v >= i + 1)

papers = {}; by_member = collections.defaultdict(set)
for rank, name, ids in M:
    for aid in ids:
        f = os.path.join(DATA, 'raw', f'{aid}.json')
        if not os.path.exists(f): continue
        for w in json.load(open(f)):
            if w['id'] not in papers:
                src = (w.get('primary_location') or {}).get('source') or {}
                papers[w['id']] = dict(t=w.get('title') or '', y=w['publication_year'], j=src.get('display_name') or '',
                    q=quart([src.get('issn_l')] + (src.get('issn') or []), w['publication_year']), c=w['cited_by_count'],
                    d=(w.get('doi') or '').replace('https://doi.org/', ''), m=[],
                    a=[au['author'].get('display_name') or '' for au in w['authorships'][:8]], n=len(w['authorships']),
                    oa=bool((w.get('primary_location') or {}).get('is_oa')), tp=w.get('type') or '',
                    i=international(w), g=topics(w.get('title') or ''))
            by_member[name].add(w['id'])
ids = list(papers); idx = {k: i for i, k in enumerate(ids)}
for name, s in by_member.items():
    for k in s: papers[k]['m'].append(name)
plist = [papers[k] for k in ids]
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
members = []
for rank, name, aids in M:
    ps = [papers[k] for k in by_member.get(name, [])]
    qc = collections.Counter(p['q'] for p in ps)
    members.append(dict(name=name, rank=rank, pubs=len(ps), cites=sum(p['c'] for p in ps), h=h([p['c'] for p in ps]),
        q1=qc['Q1'], q2=qc['Q2'], patents=pc.get(name, 0), verify=name in VERIFY, en=en_name(name, aids)))
out = dict(updated=datetime.date.today().isoformat(), papers=plist, members=members, patents=P, patents_pre=P0)
os.makedirs(SITE, exist_ok=True)
json.dump(out, open(os.path.join(SITE, 'data.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(plist), 'papers', len(members), 'members')
