import { useState, useCallback } from 'react';
import Header from './components/Header';
import SidePanel from './components/SidePanel';
import Viewport3D from './components/Viewport3D';
import TelemetryPanel from './components/TelemetryPanel';
import StressLegend from './components/StressLegend';
import AIInsightsPanel from './components/AIInsightsPanel';
import BottomBar from './components/BottomBar';
import OverviewDashboard from './components/OverviewDashboard';
import DigitalTwinView from './components/DigitalTwinView';
import ManufacturingView from './components/ManufacturingView';
import ElectricalView from './components/ElectricalView';
import CircuitDesigner from './components/CircuitDesigner';
import ChemistryLabView from './components/ChemistryLabView';
import MechanicalView from './components/MechanicalView';
import ElectricalWorkbench from './components/ElectricalWorkbench';
import MaterialsWorkbench from './components/MaterialsWorkbench';
import CadWorkbench from './components/CadWorkbench';
import KnowledgeBaseView from './components/KnowledgeBaseView';
import AssemblyBomView from './components/AssemblyBomView';
import EcsInspectorView from './components/EcsInspectorView';
import SettingsView from './components/SettingsView';
import MLLabsView from './components/MLLabsView';
import LoadingScreen from './components/LoadingScreen';

export default function App() {
  const [isLoading, setIsLoading] = useState(true);
  const [activeView, setActiveView] = useState('overview');
  const [viewHistory, setViewHistory] = useState<string[]>(['overview']);
  const [historyIndex, setHistoryIndex] = useState(0);

  const handleLoadComplete = useCallback(() => {
    setIsLoading(false);
  }, []);

  const changeActiveView = useCallback((nextView: string) => {
    if (!nextView || nextView === activeView) {
      return;
    }

    const nextHistory = historyIndex < viewHistory.length - 1
      ? viewHistory.slice(0, historyIndex + 1).concat(nextView)
      : viewHistory.concat(nextView);

    setViewHistory(nextHistory);
    setHistoryIndex(nextHistory.length - 1);
    setActiveView(nextView);
  }, [activeView, historyIndex, viewHistory]);

  const handleUndoView = useCallback(() => {
    if (historyIndex === 0) {
      return;
    }

    const previousIndex = historyIndex - 1;
    setHistoryIndex(previousIndex);
    setActiveView(viewHistory[previousIndex]);
  }, [historyIndex, viewHistory]);

  const handleRedoView = useCallback(() => {
    if (historyIndex >= viewHistory.length - 1) {
      return;
    }

    const nextIndex = historyIndex + 1;
    setHistoryIndex(nextIndex);
    setActiveView(viewHistory[nextIndex]);
  }, [historyIndex, viewHistory]);

  if (isLoading) {
    return <LoadingScreen onComplete={handleLoadComplete} />;
  }

  const renderMainContent = () => {
    switch (activeView) {
      case 'overview':
        return <OverviewDashboard />;
      
      case 'stress':
        return (
          <div className="flex h-full">
            <div className="flex-1 relative">
              <Viewport3D mode="stress" />
              <div className="absolute bottom-3 left-3">
                <StressLegend mode="stress" />
              </div>
            </div>
            <div className="w-64">
              <AIInsightsPanel />
            </div>
          </div>
        );
      
      case 'thermal':
        return (
          <div className="flex h-full">
            <div className="flex-1 relative">
              <Viewport3D mode="thermal" />
              <div className="absolute bottom-3 left-3">
                <StressLegend mode="thermal" />
              </div>
            </div>
            <div className="w-64">
              <TelemetryPanel />
            </div>
          </div>
        );
      
      case 'electrical':
        return <ElectricalView />;

      case 'electrical-lab':
        return <ElectricalWorkbench />;

      case 'materials-lab':
        return <MaterialsWorkbench />;
      
      case 'circuit-designer':
        return <CircuitDesigner />;
      
      case 'digital-twin':
        return <DigitalTwinView />;
      
      case 'manufacturing':
        return <ManufacturingView />;

      case 'chemistry-lab':
        return <ChemistryLabView />;

      case 'mechanical':
        return <MechanicalView />;

      case 'cad-workbench':
        return <CadWorkbench />;

      case 'knowledge':
        return <KnowledgeBaseView />;

      case 'assemblies':
        return <AssemblyBomView />;

      case 'ecs':
        return <EcsInspectorView />;

      case 'settings':
        return <SettingsView />;

      case 'ml-labs':
        return <MLLabsView />;
      
      default:
        return <OverviewDashboard />;
    }
  };

  return (
    <div className="h-screen w-screen flex flex-col bg-forge-bg overflow-hidden">
      <Header
        activeView={activeView}
        onViewChange={changeActiveView}
        onUndo={handleUndoView}
        onRedo={handleRedoView}
        canUndo={historyIndex > 0}
        canRedo={historyIndex < viewHistory.length - 1}
      />
      
      <div className="flex-1 flex overflow-hidden">
        <SidePanel activeView={activeView} />
        
        <div className="flex-1 flex flex-col overflow-hidden">
          {/* Main viewport area */}
          <div className="flex-1 overflow-hidden relative">
            {renderMainContent()}
            
            {/* Subtle corner vignette overlay */}
            <div className="absolute inset-0 pointer-events-none" 
              style={{
                background: 'radial-gradient(ellipse at center, transparent 50%, rgba(10,12,16,0.3) 100%)',
              }}
            />
          </div>
          
          {/* The unavailable timeline fills its parent. Bound that parent so
              the workbench keeps a scrollable, clickable viewport. */}
          <div className="h-36 max-h-[25%] shrink-0 overflow-y-auto">
            <BottomBar />
          </div>
        </div>
      </div>

      {/* Status bar at the very bottom */}
      <StatusBar />
    </div>
  );
}

function StatusBar() {
  return (
    <div className="h-6 bg-forge-surface border-t border-forge-border flex items-center px-4 gap-6 text-[8px] text-forge-text-muted">
      <span className="text-forge-warning">TELEMETRY: UNAVAILABLE</span>
      <span>SIMULATION: UNAVAILABLE</span>
      <span>REMOTE AI: UNAVAILABLE</span>
      <div className="flex-1" />
      <span className="tracking-wider">SZM FORGE</span>
    </div>
  );
}
