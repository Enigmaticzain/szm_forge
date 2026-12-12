export * from './knowledge';
export * from './materials';
export * from './structuralSolver';
export * from './geometry';
export * from './profileLoops';
// sketchModel exports SketchEntity (constrained model) which collides with
// geometry.ts SketchEntity (flat DTO). Import from './sketchModel' directly.
export type { SketchModel, SketchConstraint, SketchPoint, SketchSolveResult as SketchModelSolveResult } from './sketchModel';
export { createPlateSketch, solveSketchModel, editDimension, addConstraintAndSolve, measureSketchProfile, sketchToExtrudableEntities, formatSolveStatus } from './sketchModel';
export * from './furnitureWorkshop';
export * from './machineConfig';
export * from './storage';

export const OFFLINE_ENGINE_VERSION = '1.0.0';
export const OFFLINE_ENGINE_NAME = 'SZM Forge Offline Engine';
