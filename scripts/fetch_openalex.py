"""Download each member's 2016-2026 works from OpenAlex into data/raw/."""
import json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from members import M
RAW = os.path.join(HERE, '..', 'data', 'raw'); os.makedirs(RAW, exist_ok=True)
SEL = 'id,doi,title,publication_year,type,cited_by_count,primary_location,authorships'

def get(url):
    for _ in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'chemistry-dashboard'})
            return json.load(urllib.request.urlopen(req, timeout=120))
        except Exception as e:
            print('retry', e); time.sleep(5)
    raise RuntimeError(url)

for rank, name, ids in M:
    for aid in ids:
        works, page = [], 1
        while True:
            d = get(f'https://api.openalex.org/works?filter=author.id:{aid},publication_year:2016-2026&per_page=100&page={page}&select={SEL}')
            works += d['results']
            if len(d['results']) < 100: break
            page += 1
        json.dump(works, open(os.path.join(RAW, f'{aid}.json'), 'w'))
        print(name, aid, len(works))
