import React from 'react';
import { ViewportRenderMode } from '../types';
import { UnavailablePanel } from './UnavailablePanel';

interface Props {
  renderMode: ViewportRenderMode;
}

export const Viewport3D: React.FC<Props> = () => (
  <UnavailablePanel
    title="ENGINEERING VIEWPORT"
    detail="No validated project geometry or analysis field is loaded. The hardcoded turbine, dimensions, stress hotspots, thermal colors, and electrical arcs were removed; use a real CAD/geometry provider to populate this view."
    testId="web-viewer-viewport-unavailable"
  />
);
