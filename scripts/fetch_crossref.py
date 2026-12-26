"""Cache Crossref publication dates for every DOI in data/raw/ into data/crossref_dates.json.

Each entry holds the year of the print date, of the journal issue's print date and of the
online date. Entries without a print date are fetched again on every run, since articles in
press get one when they are assigned to an issue.
"""
import glob, json, os, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '..', 'data')
OUT = os.path.join(DATA, 'crossref_dates.json')
cache = json.load(open(OUT)) if os.path.exists(OUT) else {}

dois = set()
for f in glob.glob(os.path.join(DATA, 'raw', '*.json')):
    for w in json.load(open(f)):
        d = (w.get('doi') or '').lower().replace('https://doi.org/', '')
        if d:
            dois.add(d)
todo = sorted(d for d in dois if d not in cache or not (cache[d].get('print') or cache[d].get('issue')))
print(len(dois), 'DOIs,', len(todo), 'to fetch')


def year(m, key):
    p = (m.get(key) or {}).get('date-parts') or [[None]]
    return p[0][0] if p and p[0] else None


def get(url):
    if os.environ.get('USE_CURL'):  # some sandboxed networks only let curl through
        import subprocess
        for i in range(5):
            r = subprocess.run(['curl', '-s', '--max-time', '120', '-H', 'User-Agent: chemistry-dashboard/1.0', url], capture_output=True, text=True).stdout
            if r.startswith('Resource not found'):
                return None
            try:
                return json.loads(r)
            except Exception:
                time.sleep(5 * (i + 1))
        return None
    for i in range(5):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'chemistry-dashboard/1.0 (research record; mailto not set)'})
            return json.load(urllib.request.urlopen(req, timeout=120))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None  # DOI not registered with Crossref
            print('retry', e); time.sleep(5 * (i + 1))
        except Exception as e:
            print('retry', e); time.sleep(5 * (i + 1))
    return None


def one(d):
    r = get('https://api.crossref.org/works/' + urllib.parse.quote(d, safe='/:;()'))
    if not r or 'message' not in r:
        return d, None
    m = r['message']
    ji = m.get('journal-issue') or {}
    return d, dict(print=year(m, 'published-print'), issue=year(ji, 'published-print'),
                   online=year(m, 'published-online') or year(m, 'issued'))


from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(4) as ex:
    for n, (d, v) in enumerate(ex.map(one, todo)):
        if v:
            cache[d] = v
        if n % 100 == 99:
            print(n + 1, 'done', flush=True)
            json.dump(cache, open(OUT, 'w'), separators=(',', ':'), sort_keys=True)
json.dump(cache, open(OUT, 'w'), separators=(',', ':'), sort_keys=True)
print('cached', len(cache))
