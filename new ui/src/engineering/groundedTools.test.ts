import { describe, expect, it } from 'vitest';
import tasks from '../../../evaluation/grounded_ai/tasks.json';
import { planEngineeringTask, previewEngineeringTask } from './groundedTools';

describe('grounded engineering smoke evaluation', () => {
  for (const task of tasks) {
    it(task.id, () => {
      if (task.expected.kind === 'unsupported') expect(() => planEngineeringTask(task.intent)).toThrow();
      else expect(planEngineeringTask(task.intent)).toEqual(task.expected);
    });
  }

  it('cites exact persisted evidence and changes revision with the authored record', async () => {
    const part = { id: 'a', name: 'Imported bracket', materialId: 'm1' };
    const snapshot = { bodyParts: [part], members: [] };
    const result = await previewEngineeringTask('inspect project', JSON.stringify(snapshot));
    const changed = await previewEngineeringTask('inspect project', JSON.stringify({ ...snapshot, bodyParts: [] }));
    expect(result.revision).toMatch(/^[a-f0-9]{64}$/);
    expect(result.evidence).toEqual([part]);
    expect(changed.revision).not.toBe(result.revision);
  });
});
