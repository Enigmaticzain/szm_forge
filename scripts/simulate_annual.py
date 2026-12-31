"""Offline state model only. No Git, network, dispatch, real authorization or project writes.

Run python3 -B -m scripts.simulate_annual from the checkout root. Actors, tree
identities, receipts, test observations and merge events are synthetic inputs.
Live remote and checkout behavior requires independent integration tests.
"""
from dataclasses import dataclass, replace
from functools import wraps
from threading import RLock
from types import MappingProxyType

if __package__:
    from . import annual
else:
    import annual


class Hold(ValueError):
    """A transition failed closed."""


def check(condition, reason):
    if not condition:
        raise Hold(reason)


@dataclass(frozen=True)
class Receipt:
    task: str
    owner: str
    branch: str
    generation: int
    base: str
    repository: str = 'Enigmaticzain/szm_forge'
    target: str = 'main'


@dataclass(frozen=True)
class Report:
    receipt: Receipt
    head: str
    product: str
    tested: str
    passing: bool
    outcome: str
    inputs: tuple = ()


@dataclass(frozen=True)
class Approval:
    report: Report
    reviewer: str


@dataclass(frozen=True)
class Handoff:
    gate: str
    commit: str
    product: str


def serialized(method):
    @wraps(method)
    def guarded(self, *args, **kwargs):
        with self.lock:
            check(self.online is True, 'unavailable authority')
            return method(self, *args, **kwargs)
    return guarded


class Simulation:
    """Single-process reference transitions. Receipts are identifiers, never credentials."""

    def __init__(self, groups):
        annual.check_graph(groups)
        self.groups = groups
        self.lock = RLock()
        self.online = True
        self.index = -1
        self.claims = {}
        self.branches = {}
        self.pending = {}
        self._accepted = {}
        self.accepted = MappingProxyType(self._accepted)
        self._handoffs = {}
        self.handoffs = MappingProxyType(self._handoffs)
        self.rejections = []
        self.transfers = []

    @serialized
    def bootstrap(self, actor, handoff, observed):
        check(self.index == -1 and actor == 'owner', 'migration permission')
        check(isinstance(handoff, Handoff) and handoff.gate == '57B.001'
              and handoff.product and handoff.commit and observed == handoff, 'migration evidence')
        self._advance(handoff)

    def _advance(self, handoff):
        self._handoffs[handoff.gate] = handoff
        self.base = handoff.product
        self.index += 1
        self.current = {}
        if self.index < len(self.groups):
            group = self.groups[self.index]
            self.current = {r['id']: r for r in group}
            self.gate = group[-1]['id']

    def _inputs(self, task):
        return tuple((k, self._accepted[k].report.head) for k in self.current[task]['inputs']
                     if k in self._accepted and k not in self._handoffs)

    def _eligible(self, task, actor):
        check(task in self.current and task not in self._accepted, 'outside open batch')
        check(actor in (('integrator', 'alternate') if task == self.gate
                        else ('worker', 'replacement')), 'wrong role')
        check(all(k in self._accepted or k in self._handoffs
                  for k in self.current[task]['inputs']), 'missing dependencies')

    @serialized
    def reserve(self, task, actor, branch, base, open_prs=0):
        self._eligible(task, actor)
        check(task not in self.claims and type(open_prs) is int and open_prs == 0, 'duplicate claim')
        check(isinstance(branch, str) and branch.strip() and branch != 'main'
              and branch not in self.branches, 'branch busy')
        check(base == self.base, 'stale base')
        receipt = Receipt(task, actor, branch, 1, base)
        self.branches[branch] = task
        self.claims[task] = receipt
        return receipt

    def _live(self, receipt):
        check(isinstance(receipt, Receipt) and self.claims.get(receipt.task) == receipt,
              'inactive claim')
        check(self.branches.get(receipt.branch) == receipt.task and receipt.base == self.base,
              'unbound branch')

    @serialized
    def transfer(self, actor, old, successor, checkpoint):
        self._live(old)
        check(actor == 'owner' and successor != old.owner and isinstance(checkpoint, str)
              and checkpoint.strip(), 'missing transfer authority or checkpoint')
        self._eligible(old.task, successor)
        new = replace(old, owner=successor, generation=old.generation+1)
        self.claims[old.task] = new
        self.pending.pop(old.task, None)
        self.transfers.append((old, new, checkpoint))
        return new

    @serialized
    def submit(self, actor, report, observed, head, product, pr_count):
        check(isinstance(report, Report), 'missing report')
        receipt = report.receipt
        self._live(receipt)
        check(actor == receipt.owner and observed == receipt and type(pr_count) is int
              and pr_count == 1, 'wrong submitter or PR')
        check(all(isinstance(v, str) and v.strip() for v in (head, product))
              and (head, product) == (report.head, report.product)
              and report.tested == product and report.passing is True
              and report.outcome == 'ready', 'bad evidence')
        task = receipt.task
        check(report.inputs == self._inputs(task), 'incorrect input heads')
        if self.current[task]['phase'] >= 10:
            check(product == self.base, 'read-only product change')
        check((task, head) not in self.rejections, 'review correction required')
        self.pending[task] = report

    @serialized
    def review(self, reviewer, report, observed, head, product, approved, pr_count=1):
        check(isinstance(report, Report) and reviewer == 'reviewer', 'independent review required')
        receipt = report.receipt
        self._live(receipt)
        check(self.pending.get(receipt.task) == report, 'unsubmitted report')
        self.submit(receipt.owner, report, observed, head, product, pr_count)
        if approved is not True:
            self.pending.pop(receipt.task)
            self.rejections.append((receipt.task, head))
            raise Hold('review rejected')
        self.pending.pop(receipt.task)
        self._accepted[receipt.task] = Approval(report, reviewer)
        del self.claims[receipt.task]
        del self.branches[receipt.branch]

    @serialized
    def merge(self, actor, gate, commit, observed, parents, tests_passed):
        check(actor == 'owner' and gate in self._accepted and gate == self.gate
              and gate not in self._handoffs, 'unapproved gate')
        final = self._accepted[gate].report
        previous = next(reversed(self._handoffs.values()))
        check(isinstance(commit, str) and commit.strip() and commit != previous.commit
              and parents == (previous.commit, final.head), 'wrong ancestry')
        expected = Handoff(gate, commit, final.product)
        check(observed == expected and tests_passed is True, 'main verification failed')
        self._advance(expected)

    @property
    def released(self):
        return self.index == len(self.groups) and '599B.001' in self._handoffs


def replay():
    run = Simulation(list(annual.generate()))
    original = Handoff('57B.001', 'prior', 'original')
    run.bootstrap('owner', original, original)
    previous = original
    for group in run.groups:
        gate = group[-1]['id']
        for task in [*reversed(group[:-1]), group[-1]]:
            key = task['id']
            actor = 'integrator' if key == gate else 'worker'
            claim = run.reserve(key, actor, 'fixture/'+key, previous.product)
            product = previous.product if task['phase'] >= 10 else 'tree/'+key
            head = 'report/'+key
            inputs = tuple((k, 'report/'+k) for k in task['inputs'] if 'B.' not in k)
            report = Report(claim, head, product, product, True, 'ready', inputs)
            run.submit(actor, report, claim, head, product, 1)
            run.review('reviewer', report, claim, head, product, True)
        observed = Handoff(gate, 'merge/'+gate, product)
        run.merge('owner', gate, observed.commit, observed, (previous.commit, head), True)
        previous = observed
    check(run.released, 'incomplete replay')
    return run


if __name__ == '__main__':
    result = replay()
    print('SIMULATION ONLY:', len(result.accepted), 'synthetic approvals,',
          result.index, 'verified synthetic merge events through 599B.001')
