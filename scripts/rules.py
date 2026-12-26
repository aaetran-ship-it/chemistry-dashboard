"""Counting rules shared by the dashboard and the department database.

1. Year: a paper counts in the year of the journal issue it appeared in (as Google Scholar
   does), taken from Crossref: print date, else the issue's print date, else the online date.
   A paper that is online but not yet in an issue is never dated after the current year;
   one already placed in next year's issue counts next year.
2. Only published work counts: journal articles, reviews, letters, editorials, conference
   papers, books, book chapters and theses. Author responses to reviewers, preprints,
   retraction notices, corrections, crystal-structure datasets and front matter are left out.
3. Journal quartile: SCImago quartile of the publication year where a yearly value exists;
   a journal that left Scopus gets no quartile after its last covered year.
"""
import datetime, re

THIS_YEAR = datetime.date.today().year
INCLUDE = {'article', 'review', 'letter', 'book', 'book-chapter', 'conference-paper', 'editorial', 'dissertation'}
NOT_RESEARCH = re.compile(r'^\s*(correction|corrigendum|erratum|retraction|retracted article|expression of concern|author response|reply to|response to reviewers)\b', re.I)


def counts(w):
    """True when the OpenAlex work is published research."""
    if (w.get('type') or '') not in INCLUDE:
        return False
    return not NOT_RESEARCH.search(w.get('title') or '')


def issue_year(w, crossref):
    doi = (w.get('doi') or '').lower().replace('https://doi.org/', '')
    c = crossref.get(doi) if doi else None
    if c and (c.get('print') or c.get('issue')):
        return int(c.get('print') or c.get('issue'))  # issue already assigned: its year, even if next year
    y = (c or {}).get('online') or w.get('publication_year')
    return min(int(y), THIS_YEAR) if y else None  # online only: never after this year


def quartile(issns, year, Q):
    """Q maps ISSN (no dash) to {year: quartile}. See rule 3 above."""
    for k in issns:
        k = (k or '').replace('-', '').upper()
        if k not in Q:
            continue
        ys = {int(a): b for a, b in Q[k].items() if b}
        if not ys:
            return ''
        if year in ys:
            return ys[year]
        last, first = max(ys), min(ys)
        if year > last:
            # the newest SCImago file covers the year after it (2026 papers use 2025);
            # a journal whose coverage stopped earlier gets no quartile
            return ys[last] if last >= THIS_YEAR - 1 else ''
        if year < first:
            return ys[first]
        prev = max(a for a in ys if a < year)
        return ys[prev]
    return ''
