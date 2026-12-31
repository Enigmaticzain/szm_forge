import React from 'react';
import { UnavailablePanel } from './UnavailablePanel';

interface Props {
  visible: boolean;
}

export const ResultsViewer: React.FC<Props> = ({ visible }) => {
  if (!visible) return null;

  return (
    <UnavailablePanel
      title="RESULTS VIEWER"
      detail="No validated stress, displacement, strain, temperature, or safety-factor field is available. Synthetic contour patterns, statistics, critical regions, and exportable demo results were removed."
      testId="results-viewer-unavailable"
    />
  );
};
