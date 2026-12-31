"""Read immutable public source bytes, compare object IDs and record evidence only."""
import concurrent.futures
import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[4]


def entries():
    lines = (ROOT/'docs/engineering/REUSE.md').read_text().splitlines()
    for i, line in enumerate((x for x in lines if x.startswith('|')), 1):
        if '/blob/' not in line:
            continue
        _, name, src, oid, terms, _ = map(str.strip, line.split('|'))
        symbol, url = re.fullmatch(r'\[`(.*?)`\]\((.*?)\)', src).groups()
        path, _, anchor = url.partition('#')
        repo, ref = path.split('/blob/')
        pin, file = ref.split('/', 1)
        yield dict(id=f'U{i:03}', name=name, repository=repo, revision=pin, file=file,
                   symbol=symbol, url=url, blob=oid.strip('`'), terms=terms)


def read(url):
    repo, ref = url.split('/blob/')
    if repo == 'https://github.com/Enigmaticzain/szm_forge':
        rev, file = ref.split('/', 1)
        return subprocess.check_output(['git', 'show', rev+':'+urllib.parse.unquote(file)], cwd=ROOT, stderr=subprocess.DEVNULL)
    assert repo.startswith('https://github.com/')
    with urllib.request.urlopen(repo.replace('github.com','raw.githubusercontent.com')+'/'+ref, timeout=25) as res:
        return res.read(4000001)


def check(url):
    try:
        data = read(url)
        if len(data) > 4000000:
            return dict(error='over 4 MB')
        return dict(bytes=len(data), git_blob=hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest(),
                    sha256=hashlib.sha256(data).hexdigest())
    except Exception as err:
        return dict(error=type(err).__name__ + ' ' + str(getattr(err,'code','')))


if __name__ == '__main__':
    records = list(entries())
    urls = set()
    for row in records:
        row['evidence'] = re.findall(r'\((https://github.com/[^ )]+/blob/[^ )]+)\)', row['terms'])
        urls.update(row['evidence'] + [row['url'].split('#')[0]])
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        measured = dict(zip(sorted(urls), pool.map(check, sorted(urls))))
    for row in records:
        data = measured[row['url'].split('#')[0]]
        row.update(accessed=str(datetime.datetime.now(datetime.UTC).date()), inspection=data,
                   matches=data.get('git_blob') == row['blob'],
                   notices=[measured[url] for url in row['evidence']],
                   permission='research only. Distribution, adaptation, training and data rights unresolved')
    print(json.dumps(records, indent=2, ensure_ascii=False))
