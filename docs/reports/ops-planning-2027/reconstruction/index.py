"""Resolve annual reconstruction cases, source limits and portable skill steps offline."""
import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from scripts import annual, annual_handoff as handoff, annual_semantics as semantics
from scripts.annual_semantics import ensure

RESEARCH = HERE.parent / 'research'
HISTORY = '8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e'
GRAPH = {'explore-codebase', 'refactor-safely', 'debug-issue', 'review-changes'}
HELD = ['commercial use', 'adaptation', 'redistribution', 'training', 'asset transfer']
MISSING = ['dependency closure', 'installed bytes', 'platform qualification',
           'security review', 'independent benchmark', 'per-action rights and notices']
# PR 158 additionally excludes one PR 120 model. Never downgrade the earlier holds.
INCOMPATIBLE = {'github.com/facebookresearch/ijepa', 'github.com/galilai-group/lejepa',
                'huggingface.co/filapro/cad-recode-v1.5'}


def table(name, width):
    with (HERE / name).open(encoding='utf-8', newline='') as stream:
        rows = list(csv.reader(stream, delimiter='|'))[1:]
    ensure(all(len(row) == width and all(x.strip() for x in row) for row in rows), name)
    result = {row[0]: row[1:] for row in rows}
    ensure(len(result) == len(rows), 'Duplicate row in ' + name)
    return result


def guide(name, folder):
    path = Path(folder) / 'skills' / name / ('skill.md' if folder == '.claude' else 'SKILL.md')
    text = (ROOT / path).read_text(encoding='utf-8')
    _, header, body = text.split('---', 2)
    title = re.search(r'^name: (.+)$', header, re.M)
    ensure(text.startswith('---\n') and title and title[1].lower().replace(' ', '-') == name
           and re.search(r'^description: \S', header, re.M), 'Invalid metadata ' + str(path))
    return str(path), body.strip()


def guides():
    result = {}
    for name, (case, step, output, recovery) in table('portable.txt', 5).items():
        path, body = guide(name, '.claude' if name in GRAPH else '.agents')
        ensure(step in body and case in semantics.decisions(), 'Stale portable control ' + name)
        if name in GRAPH or name == 'anatomy-mechanical-visualization':
            for folder in ('.claude', '.gemini'):
                ensure(guide(name, folder)[1] == body, 'Divergent portable copies ' + name)
        result[name] = dict(path=path, step=step, fixture=case, output=output, recovery=recovery)
    for track in annual.stages():
        name = 'forge-' + track
        path, body = guide(name, '.agents')
        steps = re.findall(r'^[1-4]\. (.+)$', body, re.M)
        trace = re.search(r'Start at `([^`]+)`', body)
        ensure(len(steps) == 4 and trace and (ROOT / trace[1]).is_file(), 'Invalid guide ' + name)
        _, section = body.split('## Worked control')
        example, recovery = section.split('## Failure handling')
        ensure(example.strip() and recovery.strip(), 'Missing control ' + name)
        result[name] = dict(path=path, entry=trace[1], baseline=steps[0],
                            step=steps[1], comparison=steps[2], output=steps[3],
                            example=example.strip(), recovery=recovery.strip())
    ensure(len(result) == 19 and all('forge-' + x[0] in result for x in semantics.PROCEDURES.values()),
           'Missing skill')
    return result


def registry_file(name):
    """Read only local JSON objects at the reviewed PR revision."""
    path = 'docs/engineering/research/registry/' + name + '.json'
    raw = subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects',
                                   'cat-file', 'blob', HISTORY + ':' + path], cwd=ROOT)
    return json.loads(raw)


def read_registry():
    records = {}
    for name in ('design', 'expansion', 'numerics', 'tooling'):
        for row in registry_file(name):
            if row['id'].startswith('SRC-'):
                url = row['source'].split('#')[0]
                ensure(url not in records, 'Ambiguous source ' + url)
                records[url] = row
    return records


def join_record(pin, record):
    key = pin['id']
    ensure(record['source'].split('#')[0] == pin['url'].split('#')[0]
           and record['version'] == pin['revision'] and record['blob'] == pin['blob']
           and [record['terms']] == pin['evidence']
           and record.get('terms_blob', record.get('license_blob')) == pin['notices'][0]['git_blob'],
           'Different source or notice ' + key)
    return {k: record[k] for k in ('id', 'docs', 'tests', 'symbol', 'hardware', 'dependencies',
            'install', 'maintenance', 'risks', 'license', 'obligations', 'limits', 'alternatives',
            'integration', 'next', 'verified', 'commercial')}


def materials(history=False):
    refs = annual.sources()
    limits = table('comparisons.txt', 4)
    ensure(set(limits) == set(refs) and len(refs) == 107, 'Missing or unknown comparison')
    ensure(sha256((RESEARCH / 'verified.json').read_bytes()).hexdigest() ==
           'ecdd713eff1d763dba5bc34f48848425d3544dca1bb7c58c4e2b9d329ec9bd98',
           'Review changed source and notice evidence')
    details = read_registry() if history else {}
    crosswalk = handoff.coverage()[1]['sources']
    by_url = {row['source'].split('#')[0]: key for key, row in crosswalk.items()}
    result = {}
    for key, pin in refs.items():
        question, limit, alternative = limits[key]
        url = pin['url'].split('#')[0]
        result[key] = dict(pin=pin, compare_only=question, insufficient_for=limit,
                           alternative=alternative, held_uses=HELD, unresolved=MISSING,
                           research_same_file=by_url.get(url), comparisons=[], background=[])
        if url in details:
            ensure(url not in by_url or by_url[url] == details[url]['id'], 'Mismatched crosswalk ' + key)
            record = join_record(pin, details[url])
            record['registry_revision'] = HISTORY
            if url not in by_url:
                record['different_crosswalk_source'] = crosswalk[record['id']]['source']
            result[key]['historical_assessment'] = record
    if history:
        ensure(sum('historical_assessment' in r for r in result.values()) == 29,
               'Review changed source and notice matches')
    return result


def discovery(history=False):
    inventory = json.loads((RESEARCH / 'inventory.json').read_text())
    probes = json.loads((RESEARCH / 'pins.json').read_text())
    ensure(inventory.keys() == probes.keys() and len(probes) == 75, 'Missing discovery lead')
    if history:
        leads = {item['origin']: item for item in registry_file('leads')
                 if item['origin'].startswith('PR120 line ')}
        screens = registry_file('screens')
        ensure(len(leads) == len(inventory), 'Incomplete historical discovery records')
    for name, row in inventory.items():
        probe = probes[name]
        status = 'hold' if row['trial'] == 'Hold' else 'unreviewed'
        ensure(row['project'].lower() == 'https://' + name and row['revision'] == probe['revision']
               and row['decision'] == 'research only' and row['commercial'] == status,
               'Recheck discovery ' + name)
        if row['weight_file_size']:
            ensure(probe.get('error') and 'card' not in probe, 'Recheck model access ' + name)
        else:
            ensure(probe['tree'] == row['revision'] and probe['terms'], 'Recheck tree ' + name)
        classification = 'incompatible' if name in INCOMPATIBLE else 'review'
        row.update(probe=probe, held_uses=HELD, unresolved=MISSING,
                   research_revision=HISTORY, research_commercial=classification)
        if history:
            lead = leads['PR120 line ' + str(row['line'])]
            project = lead.get('repository') or lead['url'].split('/tree/')[0]
            ensure(project.lower() == row['project'].lower() and lead['revision'] == row['revision']
                   and lead['terms_reported'] == row['reported_terms']
                   and lead['commercial'] == classification, 'Different discovery evidence ' + name)
            row['research_id'] = lead['id']
            if screen := screens.get(lead['id']):
                ensure(screen['revision'] == row['revision'], 'Stale screening ' + name)
                row['historical_screen'] = screen
                row['same_notice'] = probe['terms'].get(screen['terms']) == screen['terms_blob']
    ensure(sha256((RESEARCH / 'inventory.json').read_bytes()).hexdigest() ==
           '4848401cf560f64b233c4e72df7e49046633d9736f6422f996c4f6e2a5d71fac'
           and sha256((RESEARCH / 'pins.json').read_bytes()).hexdigest() ==
           '6c4f0fb1aa4a5f09dc4408b4b7c9b033936d295fef7f887058f74c0a09ae3109',
           'Review changed discovery inventory or probes')
    return inventory


class Index:
    def __init__(self, history=False):
        self.sources = materials(history)
        self.guides = guides()
        self.leads = discovery(history)
        self.history = history
        self.cases = defaultdict(list)
        self.workers = {}
        self.groups = list(annual.generate())
        for group in self.groups:
            if group[0]['phase'] == 11:
                continue
            for row in group[:-1]:
                name = row['requirement']
                self.cases[name].append(row)
                self.workers[row['id']] = name
                if row['phase'] == 1:
                    selected = semantics.decision(row)['comparison_pin']
                    for pin in row['pins']:
                        usage = 'comparisons' if pin == selected else 'background'
                        self.sources[pin][usage].append(name)

    def skill(self, name):
        guide = self.guides[name]
        if 'fixture' not in guide:
            return guide
        row = self.cases[guide['fixture']][0]
        return dict(guide, worker=row['id'], host=row['anchor'], inputs=row['method'],
                    expected=row['target'], reject=row['negative'], verification=semantics.review(row))

    def case(self, key):
        name = self.workers.get(key, key)
        ensure(name in self.cases, 'Unknown case or core worker ' + key)
        rows = self.cases[name]
        first = rows[0]
        decision = semantics.decision(first)
        specialist, observation, reference = semantics.PROCEDURES[decision['procedure']]
        selected = decision['comparison_pin']
        return dict(case=name, title=first['title'], workflow=first['demo'], host=first['anchor'],
                    adapter=first['adapter'], limitation=first['reason'], inputs=first['method'],
                    observable=observation, expected=first['target'], reject=first['negative'],
                    independent_reference=reference, related_control=decision['prior_control'] or None,
                    distinction=decision['additional_proof'] or None, interaction=first['trial_case'],
                    scoped_comparison=self.sources.get(selected), reference_policy=semantics.reuse(first),
                    upstream_hold=decision['quarantine'] or None, coverage=first['coverage'],
                    current_selection=first['selection'],current_revision=handoff.LATEST_RESEARCH,
                    advisory=None if decision['quarantine'] else first['research'],
                    upstream_revision=handoff.EXPANDED, worker_guide=self.guides['forge-' + first['track']],
                    reviewer_guide=self.guides['forge-' + specialist],
                    stages=[dict(worker=r['id'], phase=r['phase'], integration=f"{r['set']}B.001",
                                 prerequisites=r['inputs'], scope=r['scope'], environment=r['environment'],
                                 action=semantics.instruction(r), witness=r['witness']) for r in rows],
                    regression_scope=first['scope'][2], verification=semantics.review(rows[-1]),
                    status='Planning only. Recheck caller on issued SHA. No new permission or test result.')

    def check(self):
        summary = semantics.qualify(self.groups)
        for group in self.groups:
            for r in group[:-1]:
                brief = annual.worker(r)
                for skill in ('szm-feature-reconstruction', 'forge-' + r['track']):
                    ensure(self.guides[skill]['path'] in brief, 'Missing guide in ' + r['id'])
                ensure('steps 1–3' in brief and 'steps 2–4' in brief, 'Unbound steps ' + r['id'])
        for name in self.cases:
            case = self.case(name)
            ensure([s['phase'] for s in case['stages']] == list(range(1, 11))
                   and case['expected'] and case['reject'] and case['interaction'], name)
            if case['upstream_hold']:
                # A rejected upstream suggestion may coexist with a separate annual comparison.
                ensure(case['advisory'] is None and all(case['upstream_hold'] in s['action']
                                                       for s in case['stages']), name)
        for name in self.guides:
            skill = self.skill(name)
            ensure(skill.get('example') or skill.get('expected'), 'Missing worked control ' + name)
        return dict(cases=len(self.cases), core=len(self.workers), milestones=summary['milestone'],
                    crosswalk_revision=handoff.EXPANDED, registry_revision=HISTORY if self.history else None,
                    comparisons=summary['selected_weekly_pins'], sources=len(self.sources),
                    source_notice_matches=(sum('historical_assessment' in s for s in self.sources.values())
                                           if self.history else None),
                    commercial_holds=sum(r['commercial'] == 'hold' for r in self.leads.values()),
                    unavailable_cards=sum('error' in r['probe'] for r in self.leads.values()),
                    historical_screens=(sum('historical_screen' in r for r in self.leads.values())
                                        if self.history else None),
                    discovery_leads=len(self.leads), skills=len(self.guides), grants_issued=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--history', action='store_true', help='Also inspect local PR 158 source reviews')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--case', help='Annual requirement or core assignment ID')
    mode.add_argument('--source', help='Annual U pin or discovery inventory key')
    mode.add_argument('--skill', help='Canonical guide name')
    try:
        args = parser.parse_args()
        index = Index(args.history)
        if args.case:
            output = index.case(args.case)
        elif args.skill:
            output = index.skill(args.skill)
        elif args.source:
            output = (index.sources if args.source in index.sources else index.leads)[args.source]
        else:
            output = index.check()
        print(json.dumps(output, indent=2, ensure_ascii=False))
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
