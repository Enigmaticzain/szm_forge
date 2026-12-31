import React from 'react';
import { UnavailablePanel } from './UnavailablePanel';

interface Props {
  selectedNode: string | null;
}

export const PropertyInspector: React.FC<Props> = ({ selectedNode }) => {
  if (!selectedNode) return null;

  return (
    <UnavailablePanel
      title="PROJECT PROPERTIES"
      detail="The selected demo node has no validated project geometry or material record. Volume, mass, center of mass, material properties, and thermal state were not generated."
      testId="property-inspector-unavailable"
    />
  );
};
