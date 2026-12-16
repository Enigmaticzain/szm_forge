#!/usr/bin/env python3
"""Replay 1.023 against an untouched product worktree; never implements a mate.

The JS portion calls the real project codec/occurrence helper with jsdom Storage.
The Python portion calls the real FastAPI thread route in-process. No UI, CAD
hole, joint solver, or atomic mate-commit result is inferred from these checks.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

JS = r"""
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
const [product, fixturePath] = process.argv.slice(2);
const f = JSON.parse(fs.readFileSync(fixturePath, 'utf8'));
const require = createRequire(path.join(product, 'new ui/package.json'));
const { build } = require('esbuild');
const { JSDOM } = require('jsdom');
const window = new JSDOM('', { url: 'https://fixture.invalid/' }).window;
globalThis.localStorage = window.localStorage;
Date.now = () => f.fixed_clock_ms;
async function load(relative) {
  const built = await build({entryPoints:[path.join(product, relative)], bundle:true,
    platform:'node', format:'cjs', packages:'external', write:false});
  const mod = {exports:{}};
  new Function('module', 'exports', 'require', built.outputFiles[0].text)(mod, mod.exports, require);
  return mod.exports;
}
const p = await load('new ui/src/offline/projectPersistence.ts');
const c = await load('new ui/src/offline/partContract.ts');
const clone = value => JSON.parse(JSON.stringify(value));
const digest = raw => createHash('sha256').update(raw, 'utf8').digest('hex');
const baseline = f.project_before_joint;
for (const mapping of f.identity_mapping) {
  const row = baseline.bodyParts.find(x=>x.id===mapping.legacy_body_id);
  const occurrence = baseline.partContract.occurrences.find(x=>x.instanceId===mapping.canonical_instance_id);
  const definition = baseline.partContract.definitions.find(x=>x.definitionId===mapping.definition_id);
  assert.ok(row && occurrence && definition);
  assert.equal(occurrence.definitionId,definition.definitionId);
  assert.equal(definition.source.shapeId,row.id);
  assert.deepEqual(occurrence.placement.translation,row.position);
  assert.equal(occurrence.placement.unit,row.lengthUnit);
}
const control = {...clone(baseline), bodyJoints:[clone(f.control_joint)]};
const inputBefore = JSON.stringify(f);
const raw = () => localStorage.getItem(f.storage_key);
function seed(project) {
  const result = p.persistProject(clone(project));
  assert.equal(result.ok, true);
  assert.equal(result.degraded, false);
  assert.deepEqual(result.droppedGeometry, []);
  return raw();
}
function exactState(data, expected) {
  const clean = clone(data);
  for (const field of ['bodyParts','bodyJoints','partContract','members','customMaterials','parts','sketch'])
    assert.deepEqual(clean[field], expected[field], field);
  assert.equal(clean.savedAt, f.fixed_clock_ms);
}
function errorOf(action, expected) {
  let message;
  try { action(); } catch (error) { message = error.message; }
  assert.equal(message, expected);
  return message;
}
const near = (a,b,t) => assert.ok(Math.abs(a-b)<=t, `${a} versus ${b}, tol ${t}`);
const dot = (a,b) => a.reduce((s,x,i)=>s+x*b[i],0);
const angle = (a,b) => Math.acos(Math.max(-1,Math.min(1,dot(a,b))))*180/Math.PI;
const [lower,upper] = baseline.bodyParts;
const d = f.authored_datums;
for (const part of baseline.bodyParts) assert.equal(part.lengthUnit,'m');
const seatA = lower.position.z + lower.size.z/2;
const seatB = upper.position.z - upper.size.z/2;
near(seatA, d.lower.seat_origin[2], f.arithmetic_tolerances.length_abs_m);
near(seatB, d.upper.seat_origin[2], f.arithmetic_tolerances.length_abs_m);
for (const name of ['lower','upper']) {
  near(Math.hypot(...d[name].seat_outward_normal),1,f.arithmetic_tolerances.unit_vector_abs);
  near(Math.hypot(...d[name].clearance_axis_direction),1,f.arithmetic_tolerances.unit_vector_abs);
}
const delta = d.upper.clearance_axis_origin.map((v,i)=>v-d.lower.clearance_axis_origin[i]);
const axisOffset = Math.hypot(...delta.map((v,i)=>v-dot(delta,d.lower.clearance_axis_direction)*d.lower.clearance_axis_direction[i]));
const aligned = {plate_thicknesses_mm:baseline.bodyParts.map(x=>x.size.z*1000),
  stack_thickness_mm:(lower.size.z+upper.size.z)*1000,
  seat_gap_mm:(seatB-seatA)*1000, axis_offset_mm:axisOffset*1000,
  axis_angle_deg:angle(d.lower.clearance_axis_direction,d.upper.clearance_axis_direction),
  seat_normal_dot:dot(d.lower.seat_outward_normal,d.upper.seat_outward_normal),
  seat_normal_angle_deg:angle(d.lower.seat_outward_normal,d.upper.seat_outward_normal)};
assert.deepEqual(aligned, f.cases.find(x=>x.id==='aligned_6mm_plates').expected_arithmetic);
const invertedCase = f.cases.find(x=>x.id==='inverted_mate_direction');
const invertedAngle = angle(d.lower.seat_outward_normal,invertedCase.upper_proposed_seat_normal_world);
const inverted = {seat_normal_dot:dot(d.lower.seat_outward_normal,invertedCase.upper_proposed_seat_normal_world),
  seat_normal_angle_deg:invertedAngle, error_from_opposed_deg:Math.abs(180-invertedAngle)};
assert.deepEqual(inverted,invertedCase.expected_arithmetic);
const snapshots = {unmated:seed(baseline),known_good_joint:seed(control)};
for (const [name,value] of Object.entries(snapshots)) {
  assert.equal(digest(value),f.reference_observations.storage_snapshots[name].sha256);
  assert.equal(Buffer.byteLength(value),f.reference_observations.storage_snapshots[name].bytes);
}
const reopened = p.loadPersistedProject();
assert.deepEqual(reopened.warnings, []);
exactState(reopened.data,control);
const portable = p.encodeProjectFile(clone(control));
exactState(p.decodeProjectFile(portable),control);
exactState(p.restoreProjectFile(portable),control);
exactState(p.loadPersistedProject().data,control);
assert.equal(raw(),snapshots.known_good_joint);
// Rehydrate with a fresh Storage instance, without the previous in-memory objects.
const freshWindow = new JSDOM('',{url:'https://fixture.invalid/'}).window;
globalThis.localStorage = freshWindow.localStorage;
localStorage.setItem(f.storage_key,snapshots.known_good_joint);
exactState(p.loadPersistedProject().data,control);
assert.equal(raw(),snapshots.known_good_joint);
const output = {arithmetic:{aligned,inverted}, snapshots:Object.fromEntries(
  Object.entries(snapshots).map(([name,value])=>[name,{bytes:Buffer.byteLength(value),sha256:digest(value)}])),
  valid_round_trip:{ok:true,warnings:[],joint:clone(f.control_joint),fresh_storage_reopen:true},
  refusals:[],query_only_preservation:[],unavailable:['mate direction validation','joint preview/commit','installed hardware','undo','CAD hole and placement measurement','desktop/browser acceptance']};
function refusal(candidate, expected, label) {
  const before = seed(control);
  const candidateBefore = JSON.stringify(candidate);
  const candidateRaw = JSON.stringify(candidate);
  const checks = {};
  for (const [name,fn] of [
    ['decodeProjectFile',()=>p.decodeProjectFile(candidateRaw)],
    ['restoreProjectFile',()=>p.restoreProjectFile(candidateRaw)],
    ['encodeProjectFile',()=>p.encodeProjectFile(candidate)]]) {
    checks[name] = errorOf(fn,expected);
    assert.equal(raw(),before,`${label} ${name}: recovery changed`);
    assert.equal(JSON.stringify(candidate),candidateBefore);
  }
  const saved = p.persistProject(candidate);
  assert.equal(saved.ok,false); assert.equal(saved.error,expected);
  checks.persistProject = saved;
  assert.equal(raw(),before); assert.equal(JSON.stringify(candidate),candidateBefore);
  // An already-invalid autosave is a separate startup check, not a valid recovery overwrite.
  localStorage.setItem(f.storage_key,candidateRaw);
  const invalidLoad = p.loadPersistedProject();
  assert.equal(invalidLoad.data,null); assert.deepEqual(invalidLoad.warnings,[expected]);
  assert.equal(raw(),candidateRaw);
  localStorage.setItem(f.storage_key,before);
  exactState(p.loadPersistedProject().data,control);
  output.refusals.push({case:label,diagnostic:expected,checks,
    recovery_sha256_before:digest(before),recovery_sha256_after:digest(raw()),
    input_unchanged:true,invalid_autosave:{data:null,warnings:invalidLoad.warnings,bytes_unchanged:true}});
}
const missing = f.cases.find(x=>x.id==='missing_legacy_endpoint');
for (const variant of missing.variants) {
  const joint = {...clone(f.control_joint),id:variant.joint_id,[variant.field]:missing.missing_body_id};
  refusal({...clone(baseline),bodyJoints:[joint]},
    `Joint "${joint.id}" references missing part "${missing.missing_body_id}" at ${variant.field}.`,variant.joint_id);
}
const original = f.cases.find(x=>x.id==='original_F03');
refusal(clone(original.raw_project),original.expected_diagnostic,original.id);
const missingOcc = f.cases.find(x=>x.id==='missing_occurrence_id');
const beforeOccurrence = seed(baseline);
const contract = clone(baseline.partContract);
const contractBefore = JSON.stringify(contract);
const occurrenceError = errorOf(()=>c.updateOccurrencePlacement(contract,missingOcc.instance_id,missingOcc.proposed_placement),missingOcc.expected_diagnostic);
const aliasError = errorOf(()=>c.updateOccurrencePlacement(contract,missingOcc.also_reject_body_id_as_instance_id,missingOcc.proposed_placement),
  `Unknown part occurrence "${missingOcc.also_reject_body_id_as_instance_id}".`);
assert.equal(JSON.stringify(contract),contractBefore); assert.equal(raw(),beforeOccurrence);
output.missing_occurrence = {diagnostic:occurrenceError,body_id_is_not_instance_id:aliasError,
  input_unchanged:true,recovery_sha256_before:digest(beforeOccurrence),recovery_sha256_after:digest(raw())};
for (const test of f.cases.filter(x=>x.thread_pair && x.id!=='aligned_6mm_plates')) {
  const before = seed(baseline);
  // Deliberately no assembly command: none is supplied by the accepted inputs.
  assert.equal(raw(),before);
  output.query_only_preservation.push({case:test.id,sha256:digest(before),
    scope:'seed/read only; not evidence of a rejected mate transaction'});
}
assert.equal(JSON.stringify(f),inputBefore);
output.fixture_input_unchanged = true;
console.log(JSON.stringify(output));
window.close(); freshWindow.close();
"""


def git(product: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(product), *args], text=True).strip()


def run() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product", type=Path, required=True)
    parser.add_argument("--require-compatible", choices=["matching", "wrong_hand_nut", "undeclared_nut_class", "wrong_pitch_nut"], help="Exit 1 if this actual comparison does not permit nominal compatibility; negative-control mode only.")
    args = parser.parse_args()
    product = args.product.resolve()
    fixture_path = Path(__file__).with_name("joint_cases.json")
    fixture = json.loads(fixture_path.read_text())
    head = git(product, "rev-parse", "HEAD")
    if head != fixture["product_sha"] or git(product, "status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("Use a clean detached product worktree at the fixture's exact product_sha.")
    tree = git(product, "rev-parse", "HEAD^{tree}")
    assert tree == fixture["product_tree"]
    # Bound numerical worker pools before importing the real service.
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"
    node = subprocess.run(["node", "--input-type=module", "-", str(product), str(fixture_path)], input=JS, text=True, capture_output=True)
    if node.returncode:
        raise RuntimeError(f"JS codec probe exited {node.returncode}:\n{node.stdout}\n{node.stderr}")
    output = {"product_sha": head, "product_tree": tree, "node_codec_probe": json.loads(node.stdout), "thread_pairs": {}}
    with tempfile.TemporaryDirectory(prefix="szm-1.023-documents-") as scratch:
        os.environ["SZM_CAD_DOCUMENT_DIR"] = scratch
        sys.path.insert(0, str(product))
        from fastapi.testclient import TestClient
        from cad_service import main
        from cad_service.thread_records import describe_threaded_part
        from cad_service.standard_parts import FastenerSpec

        assert Path(main.__file__).resolve().is_relative_to(product)
        files_before = sorted(str(p.relative_to(scratch)) for p in Path(scratch).rglob("*"))
        with TestClient(main.app) as client:
            for name, pair in fixture["thread_pairs"].items():
                request_before = json.dumps(pair["request"], sort_keys=True)
                response = client.post("/cad/thread-compatibility", json=pair["request"])
                assert response.status_code == pair["expected"]["http_status"], response.text
                result = response.json()
                expected = pair["expected"]
                for field in ("verdict", "nominalMatch", "verifiedFit", "fitClass"):
                    assert result[field] == expected[field], (name, field, result)
                overlap = expected["maxNominalOverlapM"]
                if overlap is None:
                    assert result["maxNominalOverlapM"] is None
                else:
                    assert math.isclose(result["maxNominalOverlapM"], overlap, abs_tol=fixture["arithmetic_tolerances"]["thread_quantity_abs_m"], rel_tol=0)
                assert [x["code"] for x in result["issues"]] == expected["issue_codes"]
                records = [describe_threaded_part(FastenerSpec(**pair["request"][key])) for key in ("a", "b")]
                threads = [record["ports"][0]["thread"] for record in records]
                anchors = fixture["thread_anchors"]
                tolerance = fixture["arithmetic_tolerances"]["thread_quantity_abs_m"]
                for field, anchor in (("majorDiameter", "bolt_major_diameter_m"), ("pitch", "bolt_pitch_m"), ("lead", "bolt_lead_m"), ("length", "bolt_threaded_length_m")):
                    assert threads[0][field]["unit"] == "m"
                    assert math.isclose(threads[0][field]["value"], anchors[anchor], abs_tol=tolerance, rel_tol=0)
                assert threads[0]["starts"] == anchors["starts"]
                assert threads[0]["hand"] == anchors["bolt_hand"]
                assert threads[0]["flankAngle"]["unit"] == "rad"
                assert math.isclose(math.degrees(threads[0]["flankAngle"]["value"]), anchors["flank_angle_deg"], abs_tol=1e-9, rel_tol=0)
                assert threads[1]["hand"] == ("left" if name == "wrong_hand_nut" else "right")
                assert math.isclose(threads[1]["length"]["value"], anchors["nut_threaded_length_m"], abs_tol=tolerance, rel_tol=0)
                assert result["parts"] == [{k:record[k] for k in ("partId", "revision")} for record in records]
                assert result["parts"] == fixture["reference_observations"]["thread_pairs"][name]["parts"]
                assert json.dumps(pair["request"], sort_keys=True) == request_before
                output["thread_pairs"][name] = {"http_status": response.status_code, "response": result, "thread_records": records, "request_unchanged": True}
        files_after = sorted(str(p.relative_to(scratch)) for p in Path(scratch).rglob("*"))
        assert files_after == files_before
        output["thread_query_document_files_unchanged"] = True
        output["kernel"] = main.KERNEL
    output["versions"] = {name: importlib.metadata.version(name) for name in ("fastapi", "starlette", "pydantic", "httpx2", "numpy", "trimesh", "manifold3d", "shapely", "mapbox-earcut")}
    output["python"] = sys.version.split()[0]
    output["limits"] = ["Python 3.12 qualified environment not established by this probe", "No geometry/mesh fit or mate transaction tested; direction is an authored analytic expectation only", "No assembly acceptance or owner decision"]
    assert not git(product, "status", "--porcelain", "--untracked-files=no")
    output["fixture_checks_passed"] = True
    rejected = bool(args.require_compatible and output["thread_pairs"][args.require_compatible]["response"]["verdict"] != "compatible")
    output["nominal_compatibility_gate"] = {"requested_pair":args.require_compatible, "refused":rejected, "note":"Read-only compatibility gate, not an assembly implementation."}
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 1 if rejected else 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except (AssertionError, ImportError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"1.023 replay failed: {type(error).__name__}: {error}", file=sys.stderr)
        sys.exit(2)
