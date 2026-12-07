export const capabilities = [
  { id: 'project', name: 'Project understanding', status: 'available' },
  { id: 'cad', name: 'CAD generation', status: 'primitive preview and insertion' },
  { id: 'assembly', name: 'Mechanical assembly', status: 'unavailable' },
  { id: 'physics', name: 'Physics reasoning', status: 'unavailable' },
  { id: 'materials', name: 'Materials selection', status: 'unavailable' },
  { id: 'simulation', name: 'Simulation execution', status: 'unavailable' },
  { id: 'manufacturing', name: 'Manufacturing planning', status: 'unavailable' },
  { id: 'verification', name: 'Design verification and optimization', status: 'unavailable' },
  { id: 'vision', name: 'Visual understanding', status: 'unavailable' },
  { id: 'causal', name: 'Causal reasoning', status: 'unavailable' },
  { id: 'learning', name: 'Action learning', status: 'opt-in session counts' },
] as const;

export interface BoxSpec {
  xMm: number;
  yMm: number;
  zMm: number;
}

export function isBoxSpec(value: BoxSpec): boolean {
  const sizes = [value.xMm, value.yMm, value.zMm];
  return sizes.every(n => Number.isFinite(n) && n >= 0.1 && n <= 10000);
}

export function planEngineeringTask(prompt: string) {
  const query = prompt.trim();
  if (/^(inspect|summarize)( the)? project$/i.test(query)) return { kind: 'inspect' } as const;
  const match = /^(?:create |add )?box (\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*mm$/i.exec(query);
  if (!match) {
    throw new Error('Supported requests are “Inspect project” and “Create box 100 x 50 x 20 mm”.');
  }
  const box = { xMm: Number(match[1]), yMm: Number(match[2]), zMm: Number(match[3]) };
  if (!isBoxSpec(box)) throw new Error('Each dimension must be between 0.1 and 10,000 mm.');
  return { kind: 'box', box, volumeMm3: box.xMm * box.yMm * box.zMm } as const;
}

export interface GroundedPreview {
  revision: string;
  fingerprint: string;
  task: ReturnType<typeof planEngineeringTask>;
  evidence: { id: string; name: string; materialId?: string }[];
  memberCount: number;
}

export async function previewEngineeringTask(prompt: string, fingerprint: string): Promise<GroundedPreview> {
  const task = planEngineeringTask(prompt);
  const document = JSON.parse(fingerprint);
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(fingerprint));
  const revision = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('');
  return {
    revision, fingerprint, task,
    evidence: document.bodyParts.slice(0, 12).map(({ id, name, materialId }: GroundedPreview['evidence'][number]) =>
      ({ id, name, materialId })),
    memberCount: document.members.length,
  };
}
