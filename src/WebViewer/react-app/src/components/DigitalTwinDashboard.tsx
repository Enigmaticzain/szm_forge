import React from 'react';
import { UnavailablePanel } from './UnavailablePanel';

export const DigitalTwinDashboard: React.FC = () => (
  <UnavailablePanel
    title="DIGITAL TWIN COMMAND CENTER"
    detail="No validated fleet or digital-twin data source is connected. Machine health, live telemetry, maintenance state, degradation, and remaining life were not generated."
    testId="digital-twin-dashboard-unavailable"
  />
);
