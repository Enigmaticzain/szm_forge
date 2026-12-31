import React from 'react';
import { Box, Palette, Ruler, Weight, Activity, Link2 } from 'lucide-react';
import { useProject } from '../store/ProjectContext';
import { HelpHint } from './ui/HelpHint';
import { tooltips } from '../data/tooltips';
import { getMaterialById } from '../offline/materials';
import { PanelHeader } from './ui/PanelHeader';

interface Props {
  selectedNode: string | null;
}

function mm(value: number, unit: 'm' | 'mm' = 'm'): string {
  const millimetres = unit === 'mm' ? value : value * 1000;
  return `${millimetres.toFixed(2)} mm`;
}

function vector(value: { x: number; y: number; z: number }, unit: 'm' | 'mm' = 'm'): string {
  return `(${mm(value.x, unit)}, ${mm(value.y, unit)}, ${mm(value.z, unit)})`;
}

function Row({ label, value, accent = false }: { label: string; value: React.ReactNode; accent?: boolean }) {
  return (
    <div className="flex items-start justify-between gap-3 py-1">
      <span className="flex-shrink-0 text-[11px] text-[var(--szm-text-muted)]">{label}</span>
      <span className={`min-w-0 break-words text-right font-mono text-[11px] ${accent ? 'text-[var(--szm-accent)]' : 'text-[var(--szm-text)]'}`}>{value}</span>
    </div>
  );
}

function Section({ title, icon, children }: { title: string; icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="border-b border-[var(--szm-border)] px-3 py-2 last:border-b-0">
      <h3 className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">
        <span className="flex items-center text-[var(--szm-text-muted)]" aria-hidden="true">{icon}</span>{title}
      </h3>
      {children}
    </section>
  );
}

export const PropertyInspector: React.FC<Props> = ({ selectedNode }) => {
  const {
    project,
    bodyParts,
    members,
    parts,
    occurrences,
    selectedOccurrenceId,
    inspect,
    customMaterials,
  } = useProject();

  const occurrenceId = selectedNode && occurrences.some(item => item.occurrenceId === selectedNode)
    ? selectedNode
    : selectedOccurrenceId;
  const occurrence = occurrenceId ? occurrences.find(item => item.occurrenceId === occurrenceId) ?? null : null;
  const directBodyPart = bodyParts.find(part => part.id === selectedNode || `body:${part.id}` === selectedNode) ?? null;
  const directMember = members.find(item => item.id === selectedNode || `member:${item.id}` === selectedNode) ?? null;
  const bodyPart = directBodyPart ?? (occurrence?.kind === 'body'
    ? bodyParts.find(part => `body:${part.id}` === occurrence.occurrenceId) ?? null : null);
  const member = directMember ?? (occurrence?.kind === 'member'
    ? members.find(item => `member:${item.id}` === occurrence.occurrenceId) ?? null : null);
  const effectiveOccurrence = bodyPart
    ? occurrences.find(item => item.occurrenceId === `body:${bodyPart.id}`) ?? occurrence
    : member
      ? occurrences.find(item => item.occurrenceId === `member:${member.id}`) ?? occurrence
      : occurrence;
  const report = effectiveOccurrence ? inspect({ occurrenceId: effectiveOccurrence.occurrenceId }) : null;
  // A solver row is evidence for exactly one authored member. Names are labels,
  // not identity; duplicate rows for one ID are ambiguous, not a reason to
  // choose whichever result happens to appear first. Body rows have no result.
  const memberResults = member ? parts.filter(part => part.memberId === member.id) : [];
  const result = memberResults.length === 1 ? memberResults[0] : null;

  const materialId = effectiveOccurrence?.materialId
    ?? (bodyPart ? bodyPart.materialId ?? null : member ? member.materialId : project?.materialId || null);
  const customMaterial = customMaterials.find(material => material.id === materialId);
  // A project record takes precedence even when its density is unavailable;
  // never borrow mechanical properties from a same-ID bundled record.
  const bundledMaterial = !customMaterial && materialId ? getMaterialById(materialId) : undefined;
  const materialName = report?.materialName ?? customMaterial?.name ?? bundledMaterial?.name ??
    (materialId ? project?.material ?? materialId : null);
  const validDensity = (value: unknown): number | null =>
    typeof value === 'number' && Number.isFinite(value) && value > 0 ? value : null;
  const density = effectiveOccurrence && report
    ? validDensity(report.densityKgM3)
    : customMaterial
      ? validDensity(customMaterial.density)
      : validDensity(bundledMaterial?.density_kg_m3);
  const triangles = bodyPart?.customGeometry
    ? Math.round((bodyPart.customGeometry.index?.count ?? bodyPart.customGeometry.attributes.position?.count ?? 0) / 3)
    : null;

  const hasSelection = Boolean(selectedNode || occurrence || bodyPart || member);

  return (
    <section className="szm-panel max-h-[46%] min-h-0 overflow-y-auto border-t border-[var(--szm-border)]" aria-label="Property inspector">
      <PanelHeader title="Properties" icon={<Box size={14} />} actions={<HelpHint text={tooltips.properties.panel} />} />
      {!hasSelection ? (
        <div className="p-4 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">
          Select a project object to inspect its authored properties and available results.
        </div>
      ) : (
        <>
          <div className="border-b border-[var(--szm-border)] px-3 py-2">
            <div className="truncate text-[12px] font-semibold text-[var(--szm-text)]">{bodyPart?.name ?? member?.name ?? report?.label ?? occurrence?.label ?? selectedNode}</div>
            <div className="mt-1 truncate font-mono text-[10px] text-[var(--szm-text-muted)]">{occurrence?.occurrenceId ?? selectedNode}</div>
          </div>

          <Section title="Geometry" icon={<Ruler size={12} />}>
            {bodyPart ? (
              <>
                <Row label="Shape" value={bodyPart.type} />
                <Row label="Authored size" value={vector(bodyPart.size, bodyPart.lengthUnit ?? 'm')} />
                <Row label="Position" value={vector(bodyPart.position, bodyPart.lengthUnit ?? 'm')} />
                <Row label="Length unit" value={bodyPart.lengthUnit ?? 'Not recorded'} />
                {triangles !== null && <Row label="Triangles" value={triangles.toLocaleString()} />}
              </>
            ) : member ? (
              <>
                <Row label="Member kind" value={member.kind} />
                <Row label="Length × height × width" value={`${mm(member.length)}, ${mm(member.height)}, ${mm(member.width)}`} />
                <Row label="Center" value={vector({ x: member.cx, y: member.cy, z: member.cz })} />
                <Row label="Attachment" value={member.attachTo ?? 'Independent'} />
              </>
            ) : report ? (
              <>
                <Row label="Definition" value={report.definitionId} />
                <Row label="Local size" value={vector(report.local.size, report.unit)} accent />
                <Row label="World position" value={vector(report.world.position)} />
                <Row label="World bounds" value={vector(report.world.size)} />
                <Row label="Revision" value={report.revision} />
              </>
            ) : (
              <Row label="Properties" value="No inspectable geometry for this selection" />
            )}
          </Section>

          <Section title="Material" icon={<Palette size={12} />}>
            <Row label="Name" value={materialName ?? 'Not assigned'} />
            {materialId && <Row label="Material ID" value={materialId} />}
            <Row label="Density" value={density !== null ? `${density.toLocaleString()} kg/m³${!customMaterial && !bundledMaterial ? ' · service' : ''}` : 'Not recorded'} />
            {bundledMaterial?.youngsModulus_GPa !== undefined && <Row label="Young’s modulus" value={`${bundledMaterial.youngsModulus_GPa} GPa`} />}
            {bundledMaterial?.poissonsRatio !== undefined && <Row label="Poisson’s ratio" value={bundledMaterial.poissonsRatio} />}
            {bundledMaterial?.yieldStrength_MPa !== undefined && <Row label="Yield strength" value={`${bundledMaterial.yieldStrength_MPa} MPa`} />}
            {bundledMaterial?.thermalConductivity_W_mK !== undefined && <Row label="Thermal conductivity" value={`${bundledMaterial.thermalConductivity_W_mK} W/(m·K)`} />}
          </Section>

          {result && (
            <Section title="Latest result" icon={<Activity size={12} />}>
              {typeof result.stress_MPa === 'number' && Number.isFinite(result.stress_MPa) && typeof result.stressRatio === 'number' && Number.isFinite(result.stressRatio) ? (
                <><Row label="Stress" value={`${result.stress_MPa.toFixed(2)} MPa`} accent /><Row label="Utilization" value={`${(result.stressRatio * 100).toFixed(1)}%`} /></>
              ) : <Row label="Analysis" value="No current solver result" />}
              <Row label="Status" value={result.status} />
            </Section>
          )}

          {project && (
            <Section title="Project" icon={<Weight size={12} />}>
              <Row label="Name" value={project.projectName} />
              {project.furnitureType === 'motor' ? (
                <Row label="Motor speed" value={project.motorRpm !== undefined ? `${project.motorRpm.toLocaleString()} RPM` : 'Not recorded'} />
              ) : (
                <Row label="Load" value={`${project.loadKg.toLocaleString()} kg`} />
              )}
              <Row label="Analysis state" value={project.aiImproved ? 'Legacy heuristic flag; not a verified AI analysis' : 'Authored project; solver results unavailable until a supported analysis runs'} />
            </Section>
          )}

          <div className="flex items-center gap-1.5 px-3 py-2 text-[10px] text-[var(--szm-text-muted)]">
            <Link2 size={11} /> Values are read from the active project; unavailable values are not estimated.
          </div>
        </>
      )}
    </section>
  );
};
