import { useState, useCallback } from 'react';
import Header from './legacy/components/Header';
import SidePanel from './legacy/components/SidePanel';
import Viewport3D from './legacy/components/Viewport3D';
import TelemetryPanel from './legacy/components/TelemetryPanel';
import StressLegend from './legacy/components/StressLegend';
import AIInsightsPanel from './legacy/components/AIInsightsPanel';
import BottomBar from './legacy/components/BottomBar';
import OverviewDashboard from './legacy/components/OverviewDashboard';
import DigitalTwinView from './legacy/components/DigitalTwinView';
import ManufacturingView from './legacy/components/ManufacturingView';
import ElectricalView from './legacy/components/ElectricalView';
import LoadingScreen from './legacy/components/LoadingScreen';
import { formatUiBuild } from './buildInfo';
import { useSimulationData } from './legacy/hooks/useSimulationData';

export default function LegacyApp() {
  const [isLoading, setIsLoading] = useState(true);
  const [activeView, setActiveView] = useState('overview');
  const { sensors, simulationTime } = useSimulationData();

  const handleLoadComplete = useCallback(() => setIsLoading(false), []);

  if (isLoading) return <LoadingScreen onComplete={handleLoadComplete} />;

  const renderMainContent = () => {
    switch (activeView) {
      case 'stress':
        return (
          <div className="flex h-full">
            <div className="flex-1 relative">
              <Viewport3D mode="stress" />
              <div className="absolute bottom-3 left-3 w-56">
                <StressLegend mode="stress" />
              </div>
            </div>
            <div className="w-64"><AIInsightsPanel /></div>
          </div>
        );
      case 'thermal':
        return (
          <div className="flex h-full">
            <div className="flex-1 relative">
              <Viewport3D mode="thermal" />
              <div className="absolute bottom-3 left-3 w-56"><StressLegend mode="thermal" /></div>
            </div>
            <div className="w-64">
              <TelemetryPanel sensors={sensors.filter(s => s.id.includes('temp') || s.id.includes('flow') || s.id.includes('press'))} />
            </div>
          </div>
        );
      case 'electrical':
        return <ElectricalView />;
      case 'digital-twin':
        return <DigitalTwinView sensors={sensors} simulationTime={simulationTime} />;
      case 'manufacturing':
        return <ManufacturingView />;
      default:
        return <OverviewDashboard sensors={sensors} simulationTime={simulationTime} />;
    }
  };

  return (
    <div className="h-screen w-screen flex flex-col bg-forge-bg overflow-hidden">
      <Header activeView={activeView} onViewChange={setActiveView} />
      <div className="flex-1 flex overflow-hidden">
        <SidePanel activeView={activeView} />
        <div className="flex-1 flex flex-col overflow-hidden">
          <div className="flex-1 overflow-hidden relative">{renderMainContent()}</div>
          <BottomBar simulationTime={simulationTime} />
        </div>
      </div>
      <StatusBar />
    </div>
  );
}

function StatusBar() {
  return (
    <div className="h-6 bg-forge-surface border-t border-forge-border flex items-center px-4 gap-4 text-[8px] text-forge-text-muted">
      <span className="text-forge-warning font-bold">ENGINEERING RESULTS: UNAVAILABLE</span>
      <span>TELEMETRY: UNAVAILABLE</span>
      <span>SOLVER: UNAVAILABLE</span>
      <div className="flex-1" />
      <span data-testid="legacy-status-build-identity">SZM FORGE {formatUiBuild()}</span>
    </div>
  );
}
