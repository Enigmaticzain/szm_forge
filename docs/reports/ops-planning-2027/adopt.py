"""Export an offline integration candidate against the exact #155 blobs. No checkout edits."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import shutil
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[3]
PIN = 'ff73ca64526cb29b796ae9584efe8f7393f80638'
EARLIER = '3b01700acc9011ff5fc75ecf3849823bdae68638'
HASHES = {
    'returns': 'f5143179dbc67d77722ecfda9be24668f7aa235d13df47d48aa40418194927f5',
    'finish': 'c9688c85fa89264aba82efa05cbe7f4be5d1cddb2ec2ce0c649cd2779583328b',
    'claims': '9ca6ddcf57bc6d44dd33d700132fb45fa86ab029dd98866628fe2cee40797c69',
}

CRITERIA = '''
def annual_criteria(task, read):
    # Self-contained for the isolated agent-return job. Only read the trusted base.
    from hashlib import sha256
    if task.startswith("ops-") or int(task.split(".")[0].rstrip("B")) < 68:
        return None
    root = "docs/engineering/annual"
    try:
        policy = json.loads(read(root + "/activation.json"), object_pairs_hook=unique)
    except ValueError as exc:
        raise ValueError(f"No trusted annual issue for {task}.md") from exc
    require(policy["enabled"] is True and policy["repository"] == REPO, "Annual issue disabled")
    name = task.split(".")[0].rstrip("B") + ".json"
    raw = read(root + "/issued/" + name).rstrip(chr(10)) + chr(10)
    require(sha256(raw.encode()).hexdigest() == policy["issues"][name], "Untrusted issue")
    checks = json.loads(raw, object_pairs_hook=unique).get(task)
    require(checks and "[negative]" in checks, f"Missing annual assignment {task}")
    return checks


'''


def change(src, old, new):
    if src.count(old) != 1:
        raise ValueError('Reconcile ownership changes before adapting')
    return src.replace(old, new)


def adapter(name, src):
    if name == 'returns':
        # Ship the same validator inside the base-only CI script. No import from the PR head.
        from inspect import getsource
        import importlib.util
        spec = importlib.util.spec_from_file_location('annual_tools', ROOT/'scripts/annual_tools.py')
        tools = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tools)
        src = change(src, 'def checklist(task):',getsource(tools.verify_result)+'\n\ndef checklist(task):')
        src = change(src, 'def checklist(task):', CRITERIA + 'def checklist(task):')
        src = change(src, '    file = root / "agent_plans/sets"', '''    annual = annual_criteria(task, lambda path: (root / path).read_text(encoding="utf-8"))
    if annual:
        return annual
    file = root / "agent_plans/sets"''')
        src = change(src, '''    if not task.startswith("ops-"):
        folder''', '''    def trusted(key):
        return annual_criteria(key, lambda path: read("show", f"{base}:{path}"))

    if not task.startswith("ops-") and not trusted(task):
        folder''')
        src = change(src, 'coverage(data, requirements(key, read("show", f"{base}:{criteria}")))',
                     '''annual_checks = trusted(key)
            coverage(data, annual_checks or requirements(key, read("show", f"{base}:{criteria}")))
            if annual_checks:
                verify_result(data, annual_checks, read)''')
    elif name == 'finish':
        if 'owner=None, review_tags=()):' in src:
            src = change(src, 'owner=None, review_tags=()):', 'owner=None, review_tags=(), permissions=None):')
            src = change(src, 'rights = api(f"repos/{REPO}/collaborators/{login}/permission")',
                         'rights = (api(f"repos/{REPO}/collaborators/{login}/permission") if permissions is None '
                         'else {"permission":permissions[login]})')
        src = change(src, '    plan.verify_checkout()', '''    plan.verify_checkout()
    if int(task.split(".")[0].rstrip("B")) >= 68:
        if __package__:
            from . import annual_runtime
        else:
            import annual_runtime
        return annual_runtime.authorize(task, number, pr["headRefOid"], main)''')
    elif name == 'claims':
        src = change(src, '    return plan.claim_terms(assignment)', '''    if re.fullmatch(r"[0-9]+B?\\.[0-9]+", assignment) and int(assignment.split(".")[0].rstrip("B")) >= 68:
        raise ClaimError("Use plan.py --annual operate for annual reservations")
    return plan.claim_terms(assignment)''')
    compile(src, name, 'exec')
    return src


def combine(out, pin, repository=ROOT):
    """Assemble only source files needed by the offline tests. Keep both input branches intact."""
    baseline = 'd460619d3b59452c34334a6e7846a3cb313b80fb'
    dirs = ['scripts','agent_plans','docs','.github','.agents/skills','.claude/skills','.gemini/skills',
            'src','cad_service','ai_service','tests','new ui/src','AGENTS.md','SECURITY.md']
    if pin != EARLIER:
        dirs.extend(['security', '.agent-skills.md'])
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp)/'ownership.tar'
        subprocess.run(['git','archive','--output',str(archive),pin,*dirs],cwd=repository,check=True)
        with tarfile.open(archive) as source:
            source.extractall(out,filter='data')
        for name in ('scripts/plan.py','agent_plans/README.md','.github/workflows/developer-tooling.yml'):
            base = Path(tmp)/'base'
            base.write_bytes(subprocess.check_output(['git','show',baseline+':'+name],cwd=ROOT))
            path = out/name
            data = subprocess.check_output(['git','merge-file','-p',ROOT/name,base,path])
            path.write_bytes(data)
    for name in ('agent_plans/annual','docs/engineering/annual','docs/reports/ops-planning-2027'):
        shutil.copytree(ROOT/name,out/name,ignore=shutil.ignore_patterns('__pycache__'))
    for pattern in ('scripts/*annual*.py','.agents/skills/forge-*/SKILL.md'):
        for file in ROOT.glob(pattern):
            target = out/file.relative_to(ROOT)
            if target.exists() and target.read_bytes()!=file.read_bytes():
                raise ValueError('Reconcile conflicting '+str(target))
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(file,target)


def private_repository(out):
    subprocess.run(['git','init','-q',str(out)],check=True)
    objects = subprocess.check_output(['git', 'rev-parse', '--path-format=absolute',
                                       '--git-path', 'objects'], cwd=ROOT)
    (out/'.git/objects/info/alternates').write_bytes(objects)


def maintenance_commit(out):
    """Merge submitted maintenance heads exclusively in the disposable store."""
    sys.path.insert(0,str(ROOT))
    from scripts import annual_transition as bridge
    def run(*args):
        return subprocess.check_output(['git','--no-replace-objects','--no-lazy-fetch',
            '-c','user.name=Rehearsal','-c','user.email=replay@localhost',*args],
            cwd=out,text=True).strip()
    tree = run('merge-tree','--write-tree',bridge.SUBMISSION,bridge.REUSE)
    if tree != bridge.COMBINED:
        raise ValueError('Reconcile the proposed maintenance tree')
    return run('commit-tree',tree,'-p',bridge.SUBMISSION,'-p',bridge.REUSE,'-m','Isolated maintenance trial')


def export(out, combined=False, pin=PIN, *, maintenance=False):
    if out.exists() or out.is_relative_to(ROOT):
        raise ValueError('Specify a new external directory')
    if maintenance and (pin != PIN or not combined):
        raise ValueError('Use --maintenance with --combined only')
    if combined:
        private_repository(out)
    repository = out if combined else ROOT
    if maintenance:
        pin = maintenance_commit(out)
    files = {}
    for name, digest in HASHES.items():
        if pin == PIN:
            digest = {'finish':'b7a526f9608c259d98aaa5c00dab3a3ed5d68950d37177bf21f2123c621ff1e9',
                      'returns':'a22848a4b7e5f232ae3f1ec93aaff018bc7650daddcec2cfc8c2c8fa9cb64c03'}.get(name,digest)
        if maintenance:
            digest = {'finish':'ec6da3190f677f4a8d98cfbb0c6655a8678e8363dcb43b2434e855bceb842508',
                      'returns':'d0c093fbbacec44c0b215ebd78d5347efc4fa486c3802a24a2a9b83a28431a72'}.get(name,digest)
        raw = subprocess.check_output(['git','--no-replace-objects','show',f'{pin}:scripts/{name}.py'], cwd=repository)
        if sha256(raw).hexdigest() != digest:
            raise ValueError('Recheck trusted ownership source')
        files[name] = adapter(name, raw.decode())
    if combined:
        combine(out, pin, repository)
    else:
        (out/'scripts').mkdir(parents=True)
    for name, source in files.items():
        (out/'scripts'/f'{name}.py').write_text(source)
    if combined:
        for ref in ('HEAD', 'refs/remotes/origin/main'):
            subprocess.run(['git','update-ref','--no-deref',ref,pin],cwd=out,check=True)
        subprocess.run(['git','read-tree',pin],cwd=out,check=True)
    print(f'Isolated adapter for {pin} at {out}. No activation.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--combined',action='store_true')
    parser.add_argument('--baseline',action='store_true')
    parser.add_argument('--maintenance',action='store_true')
    args=parser.parse_args()
    export(args.directory.resolve(),args.combined,EARLIER if args.baseline else PIN, maintenance=args.maintenance)
