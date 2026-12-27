"""Compare the unchanged selector and the proposed two-hash selector on a disposable export."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

PRODUCT = "2bf76cf45a88a84121f5037edaf091d72e1ad95f"
RESEARCH = "d5606278c452f451328a0df5cd17a0c2a23e83b8"
PRIOR = "a32664bf323eac3d0cce969742111b00a366c751"
BASE = "0b025df5bba1f5231579585f610ba5debab4b39b"
MAIN = "ff73ca64526cb29b796ae9584efe8f7393f80638"
PROFILE = "795d033938f648d08342a86cd7cf22d2cd045f09e95abf6c5df601cd47617b17"
R = "docs/engineering/research"
PART = "cad_service/standard_parts.py"


def git(*args):
    return subprocess.check_output(["git", *args])


def replay():
    # Use a fresh export of the exact tracked product, excluding user files.
    # The research CLI checks each declared source path against its Git object.
    out = Path(sys.argv[1]).resolve()
    out.mkdir(exist_ok=False)
    env = dict(os.environ, GIT_DIR=git("rev-parse", "--absolute-git-dir").decode().strip(),
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PYTHONPATH="")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        for args in [(PRODUCT,), (RESEARCH, R)]:
            with subprocess.Popen(["git", "archive", *args], stdout=subprocess.PIPE) as stream:
                subprocess.run(["tar", "-xC", temp], stdin=stream.stdout, check=True)
                if stream.wait():
                    raise RuntimeError("export failed")
        subprocess.run([sys.executable, "-IB", R+"/trials/environment.py", "--check"],
                       cwd=work, env=env, check=True)
        # Prove that reversing only main's catalogue rights delta restores
        # the exact reviewed gear source. Never change the candidate file.
        check = work / "comparison"
        (check / "cad_service").mkdir(parents=True)
        combined = (work / PART).read_bytes()
        if sha256(combined).hexdigest() != PROFILE:
            raise ValueError("unknown combined part implementation")
        (check / PART).write_bytes(combined)
        subprocess.run(["git", "apply", "-R", "-"], input=git("diff", BASE, MAIN, "--", PART),
                       cwd=check, check=True)
        if (check / PART).read_bytes() != git("show", PRIOR+":"+PART):
            raise ValueError("unexpected changes beyond the catalogue rights delta")
        selector = work/R/"evidence.py"
        source = selector.read_text()
        old = 'reg.fingerprint(reg.ROOT / "cad_service/standard_parts.py") == PROFILE'
        if source.count(old) != 1:
            raise ValueError("unreviewed selector")
        for name in ("stock", "proposed"):
            if name == "proposed":
                selector.write_text(source.replace(old, old.replace('== PROFILE', f'in (PROFILE, "{PROFILE}")')))
            env["SZM_CAD_DOCUMENT_DIR"] = str(work / ("documents-" + name))
            cmd = [sys.executable, "-B", "-m", "docs.engineering.research.trials.revalidate",
                   "--capture", PRODUCT]
            run = subprocess.run(cmd, cwd=work, env=env, stdout=subprocess.PIPE)
            (out/(name+".json")).write_bytes(run.stdout)
            data = json.loads(run.stdout)
            if data["product"] != PRODUCT or data["carried"] or len(data["results"]) != 100:
                raise ValueError("incomplete replay")
            failures = [k for k, v in data["results"].items() if v["status"] != "pass"]
            print(name, "exit", run.returncode, "failures", failures, data["results"]["EXP-0231"])
            if name == "stock":
                if run.returncode != 1 or failures != ["EXP-0231"]:
                    raise ValueError("baseline changed, inspect stock.json")
                prior = data
            else:
                run.check_returncode()
                if failures or data["results"].keys() != prior["results"].keys():
                    raise ValueError("failed or missing comparison")
                for key, before in prior["results"].items():
                    if key != "EXP-0231" and data["results"][key]["actual"] != before["actual"]:
                        raise ValueError("unexpected change in " + key)
                print("All 100 passed. Other 99 observations unchanged.")


if __name__ == "__main__":
    replay()
