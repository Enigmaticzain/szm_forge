import { describe, expect, it } from 'vitest';
import {
  memberStressRatios,
  membersToViewportBoxes,
  type StructuralMember,
} from './structuralAssembly';

function member(id: string, name: string): StructuralMember {
  return {
    id, name, kind: 'beam', length: 1, width: 0.1, height: 0.1,
    cx: 0, cy: 0, cz: 0, rotY: 0, materialId: 'MAT-STEEL-STRUCT',
    attachTo: null, attachEnd: 'end',
  };
}

describe('structural result identity', () => {
  it('uses member IDs rather than duplicate display names', () => {
    const members = [member('member-a', 'Beam'), member('member-b', 'Beam')];
    const ratios = memberStressRatios(members, [
      { name: 'Beam', memberId: 'member-a', stressRatio: 0.2 },
      { name: 'Beam', memberId: 'member-b', stressRatio: 0.8 },
      { name: 'Beam', stressRatio: 0.9 },
      { name: 'Beam', memberId: 'not-a-member', stressRatio: 1 },
    ]);
    expect(ratios).toEqual({ 'member:member-a': 0.2, 'member:member-b': 0.8 });
    expect(membersToViewportBoxes(members, ratios).map(box => box.stressRatio)).toEqual([0.2, 0.8]);
  });

  it('fails closed for missing or ambiguous solver associations', () => {
    const members = [member('member-a', 'Beam')];
    expect(memberStressRatios(members, [{ name: 'Beam', stressRatio: 0.4 }])).toEqual({});
    expect(memberStressRatios(members, [
      { name: 'Beam', memberId: 'member-a', stressRatio: 0.4 },
      { name: 'Beam', memberId: 'member-a', stressRatio: 0.4 },
    ])).toEqual({});
    expect(memberStressRatios(members, [
      { name: 'Beam', memberId: 'member-a', stressRatio: 0.4 },
      { name: 'Beam', memberId: 'member-a', stressRatio: null },
    ])).toEqual({});
    expect(membersToViewportBoxes(members, {})[0].stressRatio).toBeNull();
  });
});
