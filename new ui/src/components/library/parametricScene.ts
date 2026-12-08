/** Scene-object helpers shared by the CAD editor, Geometry Engine and workshop. */
import * as THREE from 'three';
import type { SceneObject } from '../BodyDesign/InteractivePartEditor';
import {
  getParametricDefinition,
  materialDensity,
  parametricDesignation,
  type ParametricConfig,
} from './parametricComponents';
import { createParametricGeometry, geometryVolumeMm3 } from './parametricGeometry';

export interface GeneratedParametricPart {
  object: SceneObject;
  geometry: THREE.BufferGeometry;
  volumeMm3: number;
  massKg: number;
}

export function generateParametricPart(
  config: ParametricConfig,
  objects: Pick<SceneObject, 'position' | 'size'>[] = [],
): GeneratedParametricPart {
  const geometry = createParametricGeometry(config);
  geometry.computeBoundingBox();
  const size = geometry.boundingBox!.getSize(new THREE.Vector3());
  const rightEdge = objects.reduce(
    (maximum, object) => Math.max(maximum, object.position.x + object.size.x / 2), 0,
  );
  const definition = getParametricDefinition(config.kind);
  const volumeMm3 = geometryVolumeMm3(geometry);
  const object: SceneObject = {
    id: `parametric_${config.kind}_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
    name: `${definition.name} · ${parametricDesignation(config)}`,
    type: 'custom',
    position: { x: rightEdge + size.x / 2 + 20, y: 0, z: 0 },
    size: { x: size.x, y: size.y, z: size.z },
    customGeometry: geometry,
    bendAngle: 0,
    parametric: config,
  };
  return {
    object,
    geometry,
    volumeMm3,
    massKg: volumeMm3 * materialDensity(String(config.values.materialGrade)) / 1e9,
  };
}

export function regenerateParametricObject(object: SceneObject, config: ParametricConfig): SceneObject {
  if (object.parametric?.kind !== config.kind) {
    throw new Error('A scene object cannot change its parametric component kind; add a new component instead.');
  }
  const geometry = createParametricGeometry(config);
  geometry.computeBoundingBox();
  const size = geometry.boundingBox!.getSize(new THREE.Vector3());
  return {
    ...object,
    name: `${getParametricDefinition(config.kind).name} · ${parametricDesignation(config)}`,
    parametric: { kind: config.kind, values: { ...config.values } },
    customGeometry: geometry,
    size: { x: size.x, y: size.y, z: size.z },
  };
}

/** Convert a transform-scale gesture into a one-off mesh and detach its recipe. */
export function bakeParametricScale(object: SceneObject, scale: { x: number; y: number; z: number }): SceneObject {
  const geometry = object.customGeometry?.clone();
  if (!geometry) return object;
  geometry.scale(scale.x, scale.y, scale.z);
  geometry.userData.isPreScaled = true;
  geometry.computeBoundingBox();
  const size = geometry.boundingBox!.getSize(new THREE.Vector3());
  return {
    ...object,
    customGeometry: geometry,
    parametric: undefined,
    size: { x: size.x, y: size.y, z: size.z },
  };
}
