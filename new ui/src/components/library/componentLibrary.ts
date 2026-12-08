/** Shared, license-reviewed 3D component catalogue. */
import rawManifest from '../../../public/models/workshop/manifest.json' with { type: 'json' };

export type LibraryCategory = 'mechanical' | 'robotics' | 'electronics' | 'reference';
export type LibraryFormat = 'stl' | 'glb';

export interface LibraryModel {
  id: string;
  name: string;
  category: LibraryCategory;
  family: string;
  format: LibraryFormat;
  url: string;
  units: 'mm' | 'm';
  upAxis: 'Y' | 'Z';
  dimensions: { x: number; y: number; z: number };
  bounds?: { min: number[]; max: number[] };
  designation?: string;
  tags?: string[];
  description: string;
  source: {
    path: string;
    sha256: string;
    inputs?: { path: string; sha256: string }[];
    license: string;
    licenseFile: string | null;
    attributionFile?: string;
    /** Remote third-party sources are hashed at build time, not vendored as STEP files. */
    repository?: { name: string; url: string; revision: string; path: string };
    dataset?: { id: string; url: string; sourceRevision: string; sourceFile: string };
  };
  notes: string;
  visualOnly: boolean;
  sha256: string;
}

export interface ModelManifest {
  schemaVersion: number;
  generatedBy: string;
  sourceRevision: string;
  categories: Record<LibraryCategory, string>;
  models: LibraryModel[];
}

export const MODEL_MANIFEST = rawManifest as unknown as ModelManifest;
export const COMPONENT_LIBRARY = MODEL_MANIFEST.models;
export const LIBRARY_CATEGORIES = Object.keys(MODEL_MANIFEST.categories) as LibraryCategory[];
export const LIBRARY_CATEGORY_LABELS = MODEL_MANIFEST.categories;

export const FAMILY_LABELS: Record<string, string> = {
  structural: 'Structural',
  'power-transmission': 'Power transmission',
  'articulated-arm': 'Articulated arm',
  'mobile-robot': 'Mobile robot',
  character: 'Character',
  'usb-connector': 'USB connectors',
  'board-connector': 'Board & power connectors',
  'video-connector': 'Video connectors',
  'ic-package': 'IC packages',
  'passive-smd': 'SMD passives',
  thermal: 'Thermal management',
  electromechanical: 'Relays, switches & buzzers',
  module: 'Processor modules',
};

export function getLibraryModel(id: string): LibraryModel | undefined {
  return COMPONENT_LIBRARY.find(model => model.id === id);
}

export function listLibraryModels(category?: LibraryCategory): LibraryModel[] {
  return category ? COMPONENT_LIBRARY.filter(model => model.category === category) : COMPONENT_LIBRARY;
}

export function librarySizeLabel(model: LibraryModel): string {
  const { x, y, z } = model.dimensions;
  const format = (value: number) => value >= 100 ? value.toFixed(0) : value.toFixed(2);
  return `${format(x)} × ${format(y)} × ${format(z)} ${model.units}`;
}

/** Workshop inventory uses metres and a Y-up footprint. */
export function libraryFootprint(model: LibraryModel): { x: number; y: number; z: number } {
  const scale = model.units === 'mm' ? 0.001 : 1;
  const { x, y, z } = model.dimensions;
  return model.upAxis === 'Z'
    ? { x: x * scale, y: z * scale, z: y * scale }
    : { x: x * scale, y: y * scale, z: z * scale };
}
