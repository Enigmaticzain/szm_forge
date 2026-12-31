import React from 'react';
import { UnavailablePanel } from './UnavailablePanel';

export const FleetCommand: React.FC = () => (
  <UnavailablePanel
    title="FLEET COMMAND CENTER"
    detail="No validated fleet connection is available. Fleet status, alerts, uplinks, edge compute, and autonomous operating claims were not generated."
    testId="fleet-command-unavailable"
  />
);
