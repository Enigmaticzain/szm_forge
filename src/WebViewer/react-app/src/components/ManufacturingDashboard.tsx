import React from 'react';
import { UnavailablePanel } from './UnavailablePanel';

export const ManufacturingDashboard: React.FC = () => (
  <UnavailablePanel
    title="MANUFACTURING INTELLIGENCE"
    detail="No validated BOM, DFM analysis, tolerance stack, toolpath, cost estimate, or production status is connected. Demo parts, weights, tolerances, and pipeline progress were removed."
    testId="manufacturing-dashboard-unavailable"
  />
);
