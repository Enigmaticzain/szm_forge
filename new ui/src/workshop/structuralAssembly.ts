/**
 * Structural kit: beams, rods, plates, blocks — attach + in-browser stress solver.
 */

import { getAllMaterials } from '../offline/materials';

export type MemberKind = 'beam' | 'rod' | 'plate' | 'block';

export type AttachEnd = 'start' | 'end' | 'top' | 'side';

export interface StructuralMember {
  id: string;
  name: string;
  kind: MemberKind;
  length: number;
  width: number;
  height: number;
  cx: number;
  cy: number;
  cz: number;
  rotY: number;
  materialId: string;
  attachTo: string | null;
  attachEnd: AttachEnd;
}

export interface MemberStress {
  name: string;
  stress_MPa: number;
  yield_MPa: number;
  stressRatio: number;
  status: string;
  force_N: number;
  material: string;
  kind: MemberKind;
}

export function materialCatalog() {
  return getAllMaterials().map(m => ({
    id: m.id,
    label: m.name,
    yieldMPa: m.yieldStrength_MPa,
    E_GPa: m.youngsModulus_GPa,
  }));
}

// Fallback math logic (vonMises, solveAssembly) removed — we strictly use the C++ backend now.

export function attachPosition(
  parent: StructuralMember,
  child: StructuralMember,
  end: AttachEnd
): Pick<StructuralMember, 'cx' | 'cy' | 'cz' | 'rotY'> {
  const px = parent.cx;
  const py = parent.cy;
  const pz = parent.cz;
  const L = parent.length;

  switch (end) {
    case 'end':
      return { cx: px, cy: py + L, cz: pz, rotY: parent.rotY };
    case 'start':
      return { cx: px, cy: py - child.length, cz: pz, rotY: parent.rotY };
    case 'top':
      return { cx: px, cy: py + L, cz: pz, rotY: parent.rotY };
    case 'side':
      return { cx: px + parent.width / 2 + child.width / 2, cy: py, cz: pz, rotY: parent.rotY };
    default:
      return { cx: px, cy: py + L, cz: pz, rotY: parent.rotY };
  }
}

export function createMember(
  kind: MemberKind,
  name: string,
  dims: { length: number; width: number; height: number },
  materialId: string,
  attachTo: string | null,
  attachEnd: AttachEnd,
  members: StructuralMember[]
): StructuralMember {
  const id = `m-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
  let cx = 0;
  let cy = 0;
  let cz = 0;
  let rotY = 0;

  if (attachTo) {
    const parent = members.find(m => m.id === attachTo);
    if (parent) {
      const pos = attachPosition(parent, { id, name, kind, ...dims, cx: 0, cy: 0, cz: 0, rotY: 0, materialId, attachTo, attachEnd }, attachEnd);
      cx = pos.cx;
      cy = pos.cy;
      cz = pos.cz;
      rotY = pos.rotY;
    }
  }

  return {
    id,
    name,
    kind,
    length: dims.length,
    width: dims.width,
    height: dims.height,
    cx,
    cy,
    cz,
    rotY,
    materialId,
    attachTo,
    attachEnd,
  };
}

/** Preset kits → member lists */
export function presetTable(materialId: string): StructuralMember[] {
  const top = createMember('plate', 'Tabletop', { length: 0.05, width: 1.2, height: 0.8 }, materialId, null, 'end', []);
  const legs: StructuralMember[] = [];
  const corners = [
    [-0.5, -0.35],
    [0.5, -0.35],
    [-0.5, 0.35],
    [0.5, 0.35],
  ];
  corners.forEach(([x, z], i) => {
    const leg = createMember('beam', `Leg-${i + 1}`, { length: 0.75, width: 0.08, height: 0.08 }, materialId, top.id, 'end', [top, ...legs]);
    leg.cx = x;
    leg.cz = z;
    leg.cy = 0;
    legs.push(leg);
  });
  top.cy = 0.75;
  return [top, ...legs];
}

export function presetChair(materialId: string): StructuralMember[] {
  const seat = createMember('plate', 'Seat', { length: 0.05, width: 0.55, height: 0.55 }, materialId, null, 'end', []);
  seat.cy = 0.45;
  const back = createMember('plate', 'Backrest', { length: 0.42, width: 0.55, height: 0.04 }, materialId, seat.id, 'end', [seat]);
  back.cy = 0.5;
  back.cz = -0.28;
  const legs: StructuralMember[] = [];
  [[-0.22, -0.2], [0.22, -0.2], [-0.22, 0.2], [0.22, 0.2]].forEach(([x, z], i) => {
    const leg = createMember('beam', `Leg-${i + 1}`, { length: 0.45, width: 0.06, height: 0.06 }, materialId, seat.id, 'start', [seat, back, ...legs]);
    leg.cx = x;
    leg.cz = z;
    leg.cy = 0;
    legs.push(leg);
  });
  return [seat, back, ...legs];
}

export function presetLadder(materialId: string): StructuralMember[] {
  const railL = createMember('beam', 'Rail-Left', { length: 1.5, width: 0.05, height: 0.05 }, materialId, null, 'end', []);
  railL.cx = -0.22;
  const railR = createMember('beam', 'Rail-Right', { length: 1.5, width: 0.05, height: 0.05 }, materialId, null, 'end', []);
  railR.cx = 0.22;
  const rungs: StructuralMember[] = [];
  for (let i = 0; i < 5; i++) {
    const rung = createMember('rod', `Rung-${i + 1}`, { length: 0.44, width: 0.04, height: 0.04 }, materialId, railL.id, 'side', [railL, railR, ...rungs]);
    rung.cy = 0.15 + i * 0.28;
    rung.cx = 0;
    rungs.push(rung);
  }
  return [railL, railR, ...rungs];
}

/**
 * Associate solver rows with members only by an explicit stable ID. A name is
 * not identity: duplicate names, missing IDs and ambiguous duplicate rows all
 * remain neutral in analysis views.
 */
export function memberStressRatios(
  members: readonly StructuralMember[],
  parts: readonly { name?: string; memberId?: string; stressRatio: number | null }[],
): Record<string, number> {
  const memberIds = new Set(members.map(member => member.id));
  const seen = new Set<string>();
  const ambiguous = new Set<string>();
  const ratios = new Map<string, number>();
  for (const part of parts) {
    const id = part.memberId;
    if (!id || !memberIds.has(id)) continue;
    // Even an unavailable duplicate makes the association ambiguous: choosing
    // the valid row would hide that two solver records claim this member.
    if (seen.has(id)) {
      ambiguous.add(id);
      ratios.delete(id);
      continue;
    }
    seen.add(id);
    if (typeof part.stressRatio === 'number' && Number.isFinite(part.stressRatio)) {
      ratios.set(id, part.stressRatio);
    }
  }
  for (const id of ambiguous) ratios.delete(id);
  return Object.fromEntries([...ratios].map(([id, ratio]) => [`member:${id}`, ratio]));
}

export function membersToViewportBoxes(
  members: StructuralMember[],
  partStress: Record<string, number>
): import('../utils/viewportFurniture3d').IsoBox[] {
  return members.map(m => {
    const value = partStress[`member:${m.id}`];
    const ratio = typeof value === 'number' && Number.isFinite(value) ? value : null;
    return {
      cx: m.cx,
      cy: m.cy,
      cz: m.cz,
      w: m.width,
      d: m.kind === 'rod' ? m.width : m.height,
      h: m.length,
      stressRatio: ratio,
      label: m.name,
    };
  });
}
