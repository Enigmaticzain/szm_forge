import * as THREE from 'three';

/**
 * THREE's typed primitives (BoxGeometry etc.) serialize as constructor params
 * which BufferGeometryLoader cannot rebuild. Normalize to attribute-level
 * BufferGeometry JSON — the same representation CSG/extrusion results have.
 */
export function toAttributeGeometryJson(geo: THREE.BufferGeometry): Record<string, unknown> {
  const plain = new THREE.BufferGeometry();
  for (const [name, attr] of Object.entries(geo.attributes)) {
    if ('isInterleavedBufferAttribute' in attr) {
      const packed = attr.data.array.slice(0, attr.count * attr.itemSize);
      for (let index = 0; index < attr.count; index++) {
        const offset = index * attr.data.stride + attr.offset;
        for (let component = 0; component < attr.itemSize; component++) {
          packed[index * attr.itemSize + component] = attr.data.array[offset + component];
        }
      }
      plain.setAttribute(name, new THREE.BufferAttribute(packed, attr.itemSize, attr.normalized));
    } else {
      plain.setAttribute(name, attr);
    }
  }
  if (!geo.getAttribute('position')) throw new Error('Geometry has no positions.');
  if (geo.index) plain.setIndex(geo.index);
  for (const group of geo.groups) plain.addGroup(group.start, group.count, group.materialIndex);
  return plain.toJSON() as unknown as Record<string, unknown>;
}
