"""Private, rebuildable verification journal. No cached GitHub authority."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, nullcontext
from dataclasses import dataclass
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
from typing import Callable

WIDTH = 20
FIELDS = """
number title state isDraft author {login} baseRefName headRefName headRefOid
headRepository {nameWithOwner} headRef {target{oid}} reviewDecision
reviewThreads(first:100) {pageInfo{hasNextPage} nodes{id isResolved}}
latestOpinionatedReviews(first:100) {
  pageInfo{hasNextPage} nodes{id updatedAt state body commit{oid} author{login}}
}
commits(last:1){nodes{commit{...checks}}}
mergedBy {login} mergeCommit {messageBody ...checks}
"""
CHECKS = """
fragment checks on Commit {
  oid statusCheckRollup {contexts(first:100){pageInfo{hasNextPage} nodes{
    ... on CheckRun {id name status conclusion checkSuite {branch{name} workflowRun {event workflow{name}}}}
    ... on StatusContext {id context state}
  }}}
}
"""


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def query(repository, numbers):
    owner, name = repository.split('/')
    require(0 < len(numbers) <= WIDTH and all(type(n) is int and n > 0 for n in numbers)
            and len(set(numbers)) == len(numbers), 'Invalid or duplicate PR number')
    aliases = ' '.join(f'p{n}:pullRequest(number:{n}){{...proof}}' for n in numbers)
    return (f'query {{repository(owner:"{owner}",name:"{name}") {{'
            'ref(qualifiedName:"refs/heads/main"){target{oid}} ' + aliases +
            '} rateLimit{cost remaining}} fragment proof on PullRequest {' + FIELDS + '}' + CHECKS)


def _pages(repository, numbers, api, stats, workers):
    """Fetch one bounded window, then consume it in submission order.

    No futures for later windows. A failed request aborts the observation, and
    the pool drains before any retry. Only the caller touches journal state.
    """
    def read(page):
        return api('graphql', '-f', 'query=' + query(repository, page))

    span = WIDTH * workers
    with (ThreadPoolExecutor(max_workers=workers) if workers > 1 else nullcontext()) as pool:
        for start in range(0, len(numbers), span):
            window = [numbers[i:i+WIDTH] for i in range(start, min(start+span, len(numbers)), WIDTH)]
            # Include prefetched pages even if a later evidence check refuses the window.
            stats['pages'] += len(window)
            results = list(pool.map(read, window)) if pool else [read(window[0])]
            for result in results:
                require(not result.get('errors'), 'Partial GitHub response')
                stats['points'] += result['data']['rateLimit']['cost']
            yield from zip(window, results, strict=True)


def fresh(repository, main, numbers, api, stats, *, workers=1):
    """No TTL or old page fallback. Deduplicate permission lookups only inside this observation."""
    require(type(workers) is int and 1 <= workers <= 3, 'Invalid history concurrency')
    require(all(type(n) is int and n > 0 for n in numbers), 'Invalid PR number')
    require(len(set(numbers)) == len(numbers), 'PR assigned twice')
    roles = {}
    stats.update(pages=0, points=0, rights=0, observed=0)
    for page, result in _pages(repository, numbers, api, stats, workers):
        repo = result['data']['repository']
        require(repo['ref']['target']['oid'] == main, 'Main moved during refresh')
        for n in page:
            pr = repo.get(f'p{n}')
            require(pr and pr['number'] == n and pr['baseRefName'] == 'main', f'Wrong PR #{n}')
            branch = pr['headRef']
            require((branch is None and pr['state'] in ('MERGED','CLOSED')) or
                    (branch and branch['target']['oid']==pr['headRefOid']), f'Moved branch #{n}')
            commits = pr['commits']['nodes']
            require(len(commits)==1, f'Missing head #{n}')
            checks = [commits[0]['commit']]
            if pr['mergeCommit']:
                checks.append(pr['mergeCommit'])
            pages = [pr['reviewThreads'],pr['latestOpinionatedReviews']]
            pages.extend(c['statusCheckRollup']['contexts'] for c in checks if c['statusCheckRollup'])
            require(all(p['pageInfo']['hasNextPage'] is False and isinstance(p['nodes'],list)
                        for p in pages), f'Incomplete evidence #{n}')
            permissions = {}
            for review in pr['latestOpinionatedReviews']['nodes']:
                login = (review['author'] or {}).get('login')
                if review['state']=='APPROVED' and login and re.fullmatch(r'[A-Za-z0-9-]+',login):
                    if login not in roles:
                        roles[login] = api(f'repos/{repository}/collaborators/{login}/permission')['permission']
                        stats['rights'] += 1
                    permissions[login] = roles[login]
            stats['observed'] += 1
            yield pr, permissions


@dataclass(frozen=True)
class Batch:
    gate: str
    records: int
    witnesses: dict
    replay: Callable[[], None]


def private_key(path):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd,'wb') as out:
            out.write(secrets.token_bytes(32))
    require(not path.is_symlink() and not path.stat().st_mode & 0o077, 'Unsafe index key permissions')
    key = path.read_bytes()
    require(len(key)==32, 'Recover index key or rebuild in a new directory')
    return key


def refresh(directory, revision, observe, *, rebuild=False):
    """Every first-parent gate consumes the previous one. A changed gate dirties the suffix.

    Observe inside the transaction, authenticate each positive local replay and keep an
    append-only record of attempts. Never return a prefix as a result on a failed read.
    """
    root = Path(directory)
    root.mkdir(mode=0o700,exist_ok=True)
    require(not root.is_symlink() and not root.stat().st_mode & 0o077, 'Unsafe index directory')
    db = root/'history.sqlite'
    require(not db.is_symlink(), 'Unsafe index file')
    with closing(sqlite3.connect(db,timeout=60)) as conn:
        conn.execute('PRAGMA trusted_schema=OFF')
        conn.execute('PRAGMA synchronous=FULL')
        conn.execute('BEGIN IMMEDIATE')
        key = private_key(root/'local.key')
        conn.execute('CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, '
                     'at_utc TEXT DEFAULT CURRENT_TIMESTAMP, revision TEXT, result TEXT, delta TEXT)')
        conn.execute('CREATE TABLE IF NOT EXISTS verified (position INTEGER PRIMARY KEY, '
                     'gate TEXT, inputs TEXT, proof BLOB)')
        conn.execute('CREATE TABLE IF NOT EXISTS lineage (position INTEGER PRIMARY KEY, receiving TEXT)')
        lineage = dict(conn.execute('SELECT position, receiving FROM lineage'))
        prior = conn.execute('SELECT * FROM verified ORDER BY position').fetchall()
        stats = dict(rebuilt=rebuild, checked=0, reused=0, batches=0, first_change=None, causes=[])
        delta = []
        chain = b''
        keep = 0
        dirty = rebuild
        try:
            for i,batch in enumerate(observe(stats)):
                receiving = batch.witnesses['receiving']
                require(i not in lineage or lineage[i]==receiving, 'Published receiving history rewritten')
                inputs = json.dumps(batch.witnesses,sort_keys=True,separators=(',',':'))
                chain = hmac.digest(key,chain+batch.gate.encode()+b'\0'+inputs.encode(),'sha256')
                old = prior[i] if i<len(prior) else None
                match = (old and old[:3]==(i,batch.gate,inputs) and hmac.compare_digest(old[3],chain))
                if not match and not dirty:
                    dirty = True
                    stats['first_change'] = batch.gate
                    if old:
                        previous = json.loads(old[2])
                        stats['causes'] = sorted(k for k in previous.keys() | batch.witnesses.keys()
                                                 if previous.get(k)!=batch.witnesses.get(k)) or ['integrity']
                    else:
                        stats['causes'] = ['new']
                if dirty:
                    delta.append((batch.gate,batch.witnesses))
                    batch.replay()
                    conn.execute('INSERT OR REPLACE INTO verified VALUES (?,?,?,?)',(i,batch.gate,inputs,chain))
                    stats['checked'] += batch.records
                else:
                    stats['reused'] += batch.records
                if i not in lineage:
                    conn.execute('INSERT INTO lineage VALUES (?,?)',(i,receiving))
                keep += 1
                stats['batches'] = keep
            require(keep>=max(len(prior),len(lineage)), 'Receiving history shortened. Reconcile main')
        except Exception as exc:
            conn.execute('DELETE FROM verified WHERE position >= ?', (keep,))
            stats.update(denied=type(exc).__name__,invalidated=max(0,len(prior)-keep))
            conn.execute('INSERT INTO events(revision,result,delta) VALUES (?,?,?)',
                         (revision,json.dumps(stats),json.dumps(delta)))
            conn.commit()
            raise
        conn.execute('INSERT INTO events(revision,result,delta) VALUES (?,?,?)',
                     (revision,json.dumps(stats),json.dumps(delta)))
        conn.commit()
        return stats


def audit(root, limit=20):
    path = Path(root)/'history.sqlite'
    require(path.is_file() and not path.is_symlink(), 'No local history. Do not infer completion')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as conn:
        conn.execute('PRAGMA trusted_schema=OFF')
        return [dict(event=i,utc=at,main=sha,stats=json.loads(stats))
                for i,at,sha,stats in conn.execute(
                    'SELECT id,at_utc,revision,result FROM events ORDER BY id DESC LIMIT ?', (limit,))]
