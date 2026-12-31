import type { StructuralMember } from '../workshop/structuralAssembly';
import type { FurniturePart } from '../workshop/furnitureEngine';
import { getMaterialById, getMaterialLabel } from './materials';

const G = 9.81;

interface CrossSection {
  area: number;
  I: number;
  c: number;
}

function crossSection(m: StructuralMember): CrossSection {
  const L = Math.max(m.length, 1e-4);
  const W = Math.max(m.width, 1e-4);
  const H = Math.max(m.height, 1e-4);

  if (m.kind === 'rod') {
    const d = W;
    const r = d / 2;
    const area = Math.PI * r * r;
    const I = (Math.PI * d ** 4) / 64;
    return { area, I, c: d / 2 };
  }
  if (m.kind === 'plate') {
    return { area: W * H, I: (W * H ** 3) / 12, c: H / 2 };
  }
  const area = W * H;
  let I = (W * H ** 3) / 12;
  if (I <= 0) I = (area * L * L) / 12;
  return { area, I, c: H / 2 };
}

function vonMises(axial: number, bending: number): number {
  return Math.sqrt(axial * axial + bending * bending);
}

function statusFromRatio(ratio: number): string {
  if (ratio >= 1) return 'ABOVE_YIELD';
  if (ratio >= 0.8) return 'REVIEW_REQUIRED';
  return 'CALCULATED';
}

function loadShare(member: StructuralMember, members: StructuralMember[]): number {
  let totalW = 0;
  const weights: number[] = [];
  for (const m of members) {
    const cs = crossSection(m);
    const massProxy = cs.area * m.length;
    weights.push(massProxy);
    totalW += massProxy;
  }

  const idx = members.findIndex(m => m.id === member.id);
  const base = totalW > 0 ? weights[idx] / totalW : 1 / members.length;

  let maxY = 0;
  for (const m of members) {
    maxY = Math.max(maxY, m.cy + m.length);
  }
  const topness = (member.cy + member.length) / (maxY > 0 ? maxY : 1);
  const blend = base * 0.4 + topness * 0.6;

  let sum = 0;
  for (const m of members) {
    const cs = crossSection(m);
    const my = Math.max(maxY, 1e-6);
    const t = (m.cy + m.length) / my;
    const w = base * 0.4 + t * 0.6;
    sum += w * cs.area * m.length;
  }
  const csM = crossSection(member);
  return sum > 0 ? (blend * csM.area * member.length) / sum : 1 / members.length;
}

export function solveStructural(
  members: StructuralMember[],
  materialId: string,
  loadKg: number,
): { ok: boolean; parts: FurniturePart[]; solver: string; error?: string } {
  const unavailable = (error: string) => ({
    ok: false as const,
    parts: [] as FurniturePart[],
    solver: 'SZM Offline Structural',
    error,
  });
  if (!members.length) return unavailable('No members');
  const projectMaterial = getMaterialById(materialId);
  if (materialId && (!projectMaterial
    || !Number.isFinite(projectMaterial.yieldStrength_MPa) || projectMaterial.yieldStrength_MPa <= 0
    || !Number.isFinite(projectMaterial.youngsModulus_GPa) || projectMaterial.youngsModulus_GPa <= 0)) {
    return unavailable(`Material ${materialId} has no verified structural properties.`);
  }
  if (!Number.isFinite(loadKg) || loadKg < 0) {
    return unavailable('Load must be a finite, non-negative number of kilograms.');
  }
  for (const m of members) {
    if (![m.length, m.width, m.height, m.cx, m.cy, m.cz, m.rotY].every(Number.isFinite)
      || m.length <= 0 || m.width <= 0 || m.height <= 0) {
      return unavailable(`Member ${m.name || m.id} has invalid dimensions or placement.`);
    }
    const matId = m.materialId || materialId;
    const material = getMaterialById(matId);
    if (!material || !Number.isFinite(material.yieldStrength_MPa) || material.yieldStrength_MPa <= 0
      || !Number.isFinite(material.youngsModulus_GPa) || material.youngsModulus_GPa <= 0) {
      return unavailable(`Material ${matId || '(not assigned)'} has no verified structural properties.`);
    }
  }

  const parts: FurniturePart[] = [];

  for (const m of members) {
    const matId = m.materialId || materialId;
    const material = getMaterialById(matId)!;
    const yieldMPa = material.yieldStrength_MPa;
    const E_GPa = material.youngsModulus_GPa;

    const cs = crossSection(m);
    const share = loadShare(m, members);
    const F = loadKg * G * share;
    const L = m.length;

    const sigmaAxial = Math.abs(F / Math.max(cs.area, 1e-9)) / 1e6;
    const M = (F * L) / 4;
    const sigmaBend = cs.I > 0 ? Math.abs(((M * cs.c) / cs.I) / 1e6) : 0;

    let sigma = vonMises(sigmaAxial, sigmaBend);

    if (m.kind === 'rod') {
      const E = E_GPa * 1e9;
      const r = Math.max(m.width * 0.5, 1e-4);
      const slenderness = L / r;
      if (slenderness > 80) {
        const Pcr = (Math.PI ** 2 * E * cs.I) / (4 * L * L);
        if (F > Pcr * 0.5) {
          sigma *= 1 + (F / Math.max(Pcr, 1)) * 0.35;
        }
      }
    }

    const ratio = sigma / yieldMPa;

    parts.push({
      name: m.name,
      stress_MPa: sigma,
      yield_MPa: yieldMPa,
      stressRatio: ratio,
      status: statusFromRatio(ratio),
      force_N: F,
      material: getMaterialLabel(matId),
    });
  }

  return {
    ok: true,
    parts,
    solver: 'SZM Offline Structural (bundled material properties + approximate beam/rod mechanics; not certified FEA)',
  };
}
