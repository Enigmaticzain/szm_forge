"""Validate the annual workload and reprice the one-set queue with measured read width."""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import json
import math
from pathlib import Path
import tempfile
from time import monotonic

from bench import HERE, adopt, ledger, model, schedule
from scripts import annual_index as idx


def check(ok, text):
    if not ok:
        raise ValueError(text)


def storage(groups):
    with tempfile.TemporaryDirectory() as tmp:
        claims = ledger(Path(tmp)/'adapter')
        store = claims.MemoryStore()
        state, rev = store.read()
        for n, row in enumerate(r for rows,g in groups for r in rows+[g]):
            key = row['id']
            state['receipts'][key] = dict(assignment=key, session_id='session-'+f'{n:032x}',
                branch='fixture/annual-'+key, holder='annual-engineer-'+key, base='b'*40, tested='c'*40,
                replaces=None, receipt=f'{n:032x}', recorded_at=1800000000+n)
        t = monotonic()
        store.write(state,rev)
        source, _ = store.read()
        check(source==state, 'Receipts lost on round trip')
        return dict(synthetic=True, receipts=len(source['receipts']), bytes=len(claims._encode(source)),
                    limit=claims.MAX_LEDGER_BYTES, roundtrip_seconds=round(monotonic()-t,4))


def verify_load(tracks, n):
    check(tracks['clients']==n and tracks['synthetic'] is True and tracks['ownership_source']==adopt.PIN,
          'Unidentified client workload')
    h, c = tracks['history'], tracks['claims']
    writers, reviewers = schedule.pools(n)
    check(c['distinct_ids']==10980 and c['gates']==532 and c['peak_writers']==writers
          and c['attempts']-c['refused']==10448 and c['early_gate_refused']*n==c['attempts']
          and c['early_gate_refused']==520*math.ceil(20/writers)+12, 'Concurrent reservation failure')
    check(h['individual']['checked']==h['individual']['pages']==h['individual']['rights']==10980,
          'Individual inspection count differs')
    for name, checked, reused in (('cold',10975,0), ('warm',0,10975), ('append',5,10975),
                                  ('full_warm',0,10980), ('dependency_change',5490,5490),
                                  ('recovery',10980,0), ('full_rebuild',10980,0)):
        row = h[name]
        check(row['checked']==checked and row['reused']==reused and row['observed']==checked+reused
              and row['pages']==math.ceil(row['observed']/idx.WIDTH) and row['rights']==reviewers
              and row['seconds']>0 and row['rebuilt']==(name=='full_rebuild'), 'Replay differs for '+name)
    check(h['dependency_change']['first_change']=='334B.001' and h['revocation']['invalidated']==532
          and h['revocation']['denied']=='ValueError' and h['revocation']['checked']==0,
          'Invalidation or refusal failed')


def scale(groups, n, latency):
    tracks = json.loads((HERE/f'{n}.json').read_text())
    verify_load(tracks,n)
    _, reviewers = schedule.pools(n)
    old = model.old
    s = replace(dict(old.variants(n))['combined'], reviewers=reviewers)
    raw = replace(s, minutes_per_hour=60, worker_ci=45, admin=15)

    def price(prior, passes, *, delay=0):
        pages = math.ceil(prior/idx.WIDTH)
        return ((pages + min(prior,reviewers))*passes, passes*pages*delay)

    weekly = defaultdict(Counter)
    total = Counter()
    annual = Counter()
    workers = prior = 0
    for (rows, gate), (_, service) in zip(groups,old.demand(groups,s),strict=True):
        passes = len(rows)+2
        count, _ = price(prior,passes)
        cost = Counter(previous=prior*passes, pages=math.ceil(prior/idx.WIDTH)*passes, calls=count)
        retries = sum(1 for j in range(workers+1,workers+len(rows)+1) if j%s.retry_workers==0)
        workers += len(rows)
        actual, delay = price(prior,passes+retries+2*int(bool(service['failed'])),delay=latency)
        cost.update(history_with_retries=actual,
                    all_calls=service['calls']+actual, page_seconds=delay)
        annual.update(service)
        weekly[gate['week']].update(cost)
        total.update(cost)
        prior += len(rows)+1
    check(prior==10980, 'Missing annual records')
    check(tracks['conditional_demand']==dict(runner_hours=annual['runner']/60,
          review_hours=annual['reviewer']/60, owner_hours=annual['owner']/60,
          service_calls=annual['calls']), 'Reprice projected full-year services')
    count, delay = price(prior,1,delay=latency)
    final = Counter(previous=prior,pages=math.ceil(prior/idx.WIDTH),calls=count,
                    history_with_retries=count,all_calls=count,page_seconds=delay)
    total.update(final)
    weekly[52].update(final)
    check(total['previous']==63095400,'Historical floor changed')

    def projection(service, delay):
        result = model.forecast(groups,service,history=lambda p,t:price(p,t,delay=delay))
        return {k:result[k] for k in ('last','core','calls','worker_retries','gate_retries')}

    return dict(minimum={k:total[k] for k in ('previous','pages','calls')},
                including_modeled_retries=dict(history_calls=total['history_with_retries'],
                    total_calls=total['all_calls'],peak_week_total=max(w['all_calls'] for w in weekly.values()),
                    serialized_page_hours=round(total['page_seconds']/3600,2)),
                reduction_pct=round(100*(1-total['calls']/total['previous']),3),
                peak_week_history=max(w['calls'] for w in weekly.values()),
                week52_page_hours=round(weekly[52]['pages']*latency/3600,2),
                serialized_page_hours=round(total['pages']*latency/3600,2),
                prior_model_core=model.forecast(groups,s,history=True)['core'],
                indexed_original=projection(raw,0), indexed_faster=projection(s,0),
                indexed_original_serial=projection(raw,latency), indexed_faster_serial=projection(s,latency),
                full_year_service=old.needs(groups,s))


def calculate():
    groups = list(model.old.chain())
    sample = json.loads((HERE/'probe.json').read_text())
    check(len(sample['sample']) == idx.WIDTH and sample['requests']==1 and sample['seconds']>0
          and sample['points']>0 and sample['main']==adopt.PIN, 'Remeasure selected width')
    retained = json.loads((HERE/'storage.json').read_text())
    check(retained['synthetic'] and retained['receipts']==10980 and 0<retained['bytes']<retained['limit'],
          'Storage test changed')
    return dict(width=idx.WIDTH, seconds_per_page_sample=sample['seconds'],
                assumed_weekly_calls=model.old.API, annual_teams={
                    str(n):scale(groups,n,sample['seconds']) for n in model.old.TEAMS})


def verify_git(name='git-replay.json', record=None):
    if record is None:
        record = json.loads((HERE/name).read_text())
    check('No production credit' in record['scope'] and record['ownership']==adopt.PIN,
          'Wrong rehearsal basis')
    replay = record['sets']
    check(len(replay)==2 and replay[0]['received']==replay[1]['input'], 'Broken receiving chain')
    for i,item in enumerate(replay,1):
        controls = {'duplicate owner refused', 'overlapping scope refused', 'replacement acquired original branch',
                    'failed CI routed and exact head rechecked', 'duplicate PR held',
                    'wrong receiving tree refused', 'old report rejected on new base',
                    'indexed permission loss, review refusal, moved branch and failed receiving CI held',
                    'changed receipt and superseding PR held, resolver verified one subsequent group'}
        if name=='transfer.json':
            controls.add('former owner could not stamp after transfer')
        if i==1:
            controls.add('wrong revision failed, repaired on same ID')
        check(controls<=set(item['controls']) and item['transport_rows']==142 and item['batch']==67+i
              and len({item['input'],item['gate_head'],item['received']})==3,
              'Missing transfer or rejection evidence')
        h = item['history']
        check(h['append']['checked']==21 and h['rebuild']['checked']==h['warm']['reused']==21*i
              and h['warm']['checked']==0 and h['warm']['pages']==math.ceil(21*i/idx.WIDTH)
              and item['next']==f'{i+68}.001', 'Git evidence mismatch')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true')
    p.add_argument('--receipt-size',action='store_true')
    args=p.parse_args()
    if args.receipt_size:
        print(json.dumps(storage(list(model.old.chain())),indent=2))
    elif args.check:
        check(calculate()==json.loads((HERE/'comparison.json').read_text()),'Reconcile changed estimates')
        verify_git()
        verify_git('transfer.json')
        print('Verified four full-program contention runs, replay, recovery and forecasts')
    else:
        print(json.dumps(calculate(),indent=2))
