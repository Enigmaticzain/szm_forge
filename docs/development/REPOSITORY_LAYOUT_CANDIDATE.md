# Repository layout migration candidate

Current main: 03bd467badc9d82b7d60a0f5bf8a612ba163a1cc. Original architecture proposal: e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d. This candidate preserves current plan, owner record, agent instructions, workflows and submodule pointers. Exact content-preserving path moves: 107. Updated existing path consumers and historical indexes: 16.

## Moved paths

| Old | New |
| --- | --- |
| `webp_frames/frame_00000.jpg` | `assets/demo-media/video/frames/frame_00000.jpg` |
| `szm_forge_hackathon_demo.mp4` | `assets/demo-media/video/szm_forge_hackathon_demo.mp4` |
| `video.mp4` | `assets/demo-media/video/video.mp4` |
| `ai.mp3` | `assets/demo-media/voiceover/ai.mp3` |
| `audio_durations.json` | `assets/demo-media/voiceover/audio_durations.json` |
| `cad.mp3` | `assets/demo-media/voiceover/cad.mp3` |
| `concat_audio.txt` | `assets/demo-media/voiceover/concat_audio.txt` |
| `dt.mp3` | `assets/demo-media/voiceover/dt.mp3` |
| `intro.mp3` | `assets/demo-media/voiceover/intro.mp3` |
| `sim.mp3` | `assets/demo-media/voiceover/sim.mp3` |
| `voiceover_full.mp3` | `assets/demo-media/voiceover/voiceover_full.mp3` |
| `code` | `docs/history/imported_code/legacy-core-cmake.txt` |
| `code2` | `docs/history/imported_code/legacy-cpp-bundle.txt` |
| `code 3` | `docs/history/imported_code/retired-typescript-bundle.txt` |
| `CMakeLists_LegendaryAI.txt` | `docs/history/legacy-build-configs/CMakeLists_LegendaryAI.txt` |
| `temp_offline_extract/new ui/chair-workflow-result.png` | `old_versions/offline_ui_snapshot/new ui/chair-workflow-result.png` |
| `temp_offline_extract/new ui/index.html` | `old_versions/offline_ui_snapshot/new ui/index.html` |
| `temp_offline_extract/new ui/ladder-workflow-result.png` | `old_versions/offline_ui_snapshot/new ui/ladder-workflow-result.png` |
| `temp_offline_extract/new ui/package-lock.json` | `old_versions/offline_ui_snapshot/new ui/package-lock.json` |
| `temp_offline_extract/new ui/package.json` | `old_versions/offline_ui_snapshot/new ui/package.json` |
| `temp_offline_extract/new ui/scripts/user-furniture-flow.mjs` | `old_versions/offline_ui_snapshot/new ui/scripts/user-furniture-flow.mjs` |
| `temp_offline_extract/new ui/scripts/user-ladder-flow.mjs` | `old_versions/offline_ui_snapshot/new ui/scripts/user-ladder-flow.mjs` |
| `temp_offline_extract/new ui/src/App.tsx` | `old_versions/offline_ui_snapshot/new ui/src/App.tsx` |
| `temp_offline_extract/new ui/src/LegacyApp.tsx` | `old_versions/offline_ui_snapshot/new ui/src/LegacyApp.tsx` |
| `temp_offline_extract/new ui/src/ModernApp.tsx` | `old_versions/offline_ui_snapshot/new ui/src/ModernApp.tsx` |
| `temp_offline_extract/new ui/src/ai/knowledgeBase.ts` | `old_versions/offline_ui_snapshot/new ui/src/ai/knowledgeBase.ts` |
| `temp_offline_extract/new ui/src/ai/localLanguageModel.ts` | `old_versions/offline_ui_snapshot/new ui/src/ai/localLanguageModel.ts` |
| `temp_offline_extract/new ui/src/components/AIChatBot.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/AIChatBot.tsx` |
| `temp_offline_extract/new ui/src/components/AIWorkspace.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/AIWorkspace.tsx` |
| `temp_offline_extract/new ui/src/components/AnalysisPanel.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/AnalysisPanel.tsx` |
| `temp_offline_extract/new ui/src/components/BodyDesign/AssemblyView.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/BodyDesign/AssemblyView.tsx` |
| `temp_offline_extract/new ui/src/components/BodyDesign/BodyDesignLayout.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/BodyDesign/BodyDesignLayout.tsx` |
| `temp_offline_extract/new ui/src/components/BodyDesign/ChainSprocketLab.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/BodyDesign/ChainSprocketLab.tsx` |
| `temp_offline_extract/new ui/src/components/BodyDesign/ComponentDesignView.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/BodyDesign/ComponentDesignView.tsx` |
| `temp_offline_extract/new ui/src/components/BodyDesign/InteractiveAssemblyEditor.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/BodyDesign/InteractiveAssemblyEditor.tsx` |
| `temp_offline_extract/new ui/src/components/BodyDesign/InteractivePartEditor.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/BodyDesign/InteractivePartEditor.tsx` |
| `temp_offline_extract/new ui/src/components/BodyDesign/MaterialSelectionView.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/BodyDesign/MaterialSelectionView.tsx` |
| `temp_offline_extract/new ui/src/components/Code8LibraryPanel.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/Code8LibraryPanel.tsx` |
| `temp_offline_extract/new ui/src/components/ContextMenu.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/ContextMenu.tsx` |
| `temp_offline_extract/new ui/src/components/DesigningWorkspace.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/DesigningWorkspace.tsx` |
| `temp_offline_extract/new ui/src/components/DigitalTwinDashboard.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/DigitalTwinDashboard.tsx` |
| `temp_offline_extract/new ui/src/components/FleetCommand.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/FleetCommand.tsx` |
| `temp_offline_extract/new ui/src/components/FurnitureWorkshopPanel.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/FurnitureWorkshopPanel.tsx` |
| `temp_offline_extract/new ui/src/components/InteractivePhysicsViewport.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/InteractivePhysicsViewport.tsx` |
| `temp_offline_extract/new ui/src/components/LoadingScreen.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/LoadingScreen.tsx` |
| `temp_offline_extract/new ui/src/components/ManufacturingDashboard.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/ManufacturingDashboard.tsx` |
| `temp_offline_extract/new ui/src/components/MaterialLibrary.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/MaterialLibrary.tsx` |
| `temp_offline_extract/new ui/src/components/NotificationCenter.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/NotificationCenter.tsx` |
| `temp_offline_extract/new ui/src/components/PhysicsWorkspace.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/PhysicsWorkspace.tsx` |
| `temp_offline_extract/new ui/src/components/ProjectHierarchy.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/ProjectHierarchy.tsx` |
| `temp_offline_extract/new ui/src/components/ProjectStudio/ProjectStudio.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/ProjectStudio/ProjectStudio.tsx` |
| `temp_offline_extract/new ui/src/components/PropertyInspector.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/PropertyInspector.tsx` |
| `temp_offline_extract/new ui/src/components/Resizer.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/Resizer.tsx` |
| `temp_offline_extract/new ui/src/components/ResultsViewer.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/ResultsViewer.tsx` |
| `temp_offline_extract/new ui/src/components/SettingsPanel.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/SettingsPanel.tsx` |
| `temp_offline_extract/new ui/src/components/SimulationWorkspace.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/SimulationWorkspace.tsx` |
| `temp_offline_extract/new ui/src/components/StructuralWorkshopPanel.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/StructuralWorkshopPanel.tsx` |
| `temp_offline_extract/new ui/src/components/TimelineBar.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/TimelineBar.tsx` |
| `temp_offline_extract/new ui/src/components/TopCommandBar.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/TopCommandBar.tsx` |
| `temp_offline_extract/new ui/src/components/Viewport3D.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/Viewport3D.tsx` |
| `temp_offline_extract/new ui/src/components/ViewportShell.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/ViewportShell.tsx` |
| `temp_offline_extract/new ui/src/components/ViewportThree.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/ViewportThree.tsx` |
| `temp_offline_extract/new ui/src/components/WorkspaceLayout.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/WorkspaceLayout.tsx` |
| `temp_offline_extract/new ui/src/components/ui/HelpHint.tsx` | `old_versions/offline_ui_snapshot/new ui/src/components/ui/HelpHint.tsx` |
| `temp_offline_extract/new ui/src/data/mockData.ts` | `old_versions/offline_ui_snapshot/new ui/src/data/mockData.ts` |
| `temp_offline_extract/new ui/src/data/tooltips.ts` | `old_versions/offline_ui_snapshot/new ui/src/data/tooltips.ts` |
| `temp_offline_extract/new ui/src/index.css` | `old_versions/offline_ui_snapshot/new ui/src/index.css` |
| `temp_offline_extract/new ui/src/legacy/components/AIInsightsPanel.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/AIInsightsPanel.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/BottomBar.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/BottomBar.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/DigitalTwinView.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/DigitalTwinView.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/ElectricalView.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/ElectricalView.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/Header.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/Header.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/LoadingScreen.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/LoadingScreen.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/ManufacturingView.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/ManufacturingView.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/OptimizationChart.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/OptimizationChart.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/OverviewDashboard.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/OverviewDashboard.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/SidePanel.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/SidePanel.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/StressLegend.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/StressLegend.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/TelemetryPanel.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/TelemetryPanel.tsx` |
| `temp_offline_extract/new ui/src/legacy/components/Viewport3D.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/components/Viewport3D.tsx` |
| `temp_offline_extract/new ui/src/legacy/hooks/useAnimationFrame.ts` | `old_versions/offline_ui_snapshot/new ui/src/legacy/hooks/useAnimationFrame.ts` |
| `temp_offline_extract/new ui/src/legacy/hooks/useSimulationData.ts` | `old_versions/offline_ui_snapshot/new ui/src/legacy/hooks/useSimulationData.ts` |
| `temp_offline_extract/new ui/src/legacy/index.css` | `old_versions/offline_ui_snapshot/new ui/src/legacy/index.css` |
| `temp_offline_extract/new ui/src/legacy/main.tsx` | `old_versions/offline_ui_snapshot/new ui/src/legacy/main.tsx` |
| `temp_offline_extract/new ui/src/legacy/utils/cn.ts` | `old_versions/offline_ui_snapshot/new ui/src/legacy/utils/cn.ts` |
| `temp_offline_extract/new ui/src/main.tsx` | `old_versions/offline_ui_snapshot/new ui/src/main.tsx` |
| `temp_offline_extract/new ui/src/services/code8Api.ts` | `old_versions/offline_ui_snapshot/new ui/src/services/code8Api.ts` |
| `temp_offline_extract/new ui/src/services/forgeApi.ts` | `old_versions/offline_ui_snapshot/new ui/src/services/forgeApi.ts` |
| `temp_offline_extract/new ui/src/services/furnitureWorkshop.ts` | `old_versions/offline_ui_snapshot/new ui/src/services/furnitureWorkshop.ts` |
| `temp_offline_extract/new ui/src/services/structuralApi.ts` | `old_versions/offline_ui_snapshot/new ui/src/services/structuralApi.ts` |
| `temp_offline_extract/new ui/src/services/tableWorkshop.ts` | `old_versions/offline_ui_snapshot/new ui/src/services/tableWorkshop.ts` |
| `temp_offline_extract/new ui/src/store/BackendContext.tsx` | `old_versions/offline_ui_snapshot/new ui/src/store/BackendContext.tsx` |
| `temp_offline_extract/new ui/src/store/ForgeStoreContext.tsx` | `old_versions/offline_ui_snapshot/new ui/src/store/ForgeStoreContext.tsx` |
| `temp_offline_extract/new ui/src/store/ProjectContext.tsx` | `old_versions/offline_ui_snapshot/new ui/src/store/ProjectContext.tsx` |
| `temp_offline_extract/new ui/src/store/ThemeContext.tsx` | `old_versions/offline_ui_snapshot/new ui/src/store/ThemeContext.tsx` |
| `temp_offline_extract/new ui/src/store/TooltipContext.tsx` | `old_versions/offline_ui_snapshot/new ui/src/store/TooltipContext.tsx` |
| `temp_offline_extract/new ui/src/store/useForgeStore.ts` | `old_versions/offline_ui_snapshot/new ui/src/store/useForgeStore.ts` |
| `temp_offline_extract/new ui/src/types/index.ts` | `old_versions/offline_ui_snapshot/new ui/src/types/index.ts` |
| `temp_offline_extract/new ui/src/utils/cn.ts` | `old_versions/offline_ui_snapshot/new ui/src/utils/cn.ts` |
| `temp_offline_extract/new ui/src/utils/stressColor.ts` | `old_versions/offline_ui_snapshot/new ui/src/utils/stressColor.ts` |
| `temp_offline_extract/new ui/src/utils/viewportFurniture3d.ts` | `old_versions/offline_ui_snapshot/new ui/src/utils/viewportFurniture3d.ts` |
| `temp_offline_extract/new ui/src/workshop/furnitureEngine.ts` | `old_versions/offline_ui_snapshot/new ui/src/workshop/furnitureEngine.ts` |
| `temp_offline_extract/new ui/src/workshop/structuralAssembly.ts` | `old_versions/offline_ui_snapshot/new ui/src/workshop/structuralAssembly.ts` |
| `temp_offline_extract/new ui/table-workflow-result.png` | `old_versions/offline_ui_snapshot/new ui/table-workflow-result.png` |
| `temp_offline_extract/new ui/tsconfig.json` | `old_versions/offline_ui_snapshot/new ui/tsconfig.json` |
| `temp_offline_extract/new ui/vite.config.ts` | `old_versions/offline_ui_snapshot/new ui/vite.config.ts` |
| `count_braces.cpp` | `scripts/diagnostics/count_braces.cpp` |

## Deliberately deferred

- `CLEAR_UI_COMPLETE.txt`: already moved
- `CLEAR_UI_VISUAL_GUIDE.txt`: already moved
- `IMPROVEMENTS_CHECKLIST.txt`: already moved
- `LEGENDARY_AI_DELIVERABLES.txt`: already moved
- `agent.py`: runtime/script dependency review
- `generate_plans.py`: already retired
- `scrub.py`: runtime/script dependency review
- `szm_agent.py`: runtime/script dependency review
- `server.py`: runtime/script dependency review
- `test.cpp`: runtime/script dependency review
- `scene_test.json`: runtime/script dependency review
- `tests/test_server.py`: non-exact rename
- The primary UI rename (#22), competing archive layout (#21), executable helpers, media-generator behavior, workflow/security changes, agent adapters, old dispatcher and submodule pin changes require a separate integrated review. Original #50 is a parent, so its entire history remains accessible. This candidate only implements the selected exact path changes and their consumers, not approval of every original proposal.

Run dependency reference checks, the current plan check, developer tooling, all active build paths and a packaged launch before promoting. No new product approval has been made.

## Hierarchy consolidation (#21 continuation)

The follow-up preserves the entire original #21 history while basing its tree on the current #50 migration candidate. It moves four complete subtrees without discarding divergent contents: old_versions → archive/legacy-ui; upgrades → archive/imported-code; visualization new → experimental/visualization-ui; szm-autonomous-offline-system → experimental/autonomous-ai-ui. Two old workstation-specific media scripts move to archive/demo-tools. Index documents are updated separately. This is a migration candidate; check all active path references and full packaging before promotion. The primary UI and active service paths stay stable until Set 2 integration.


## Active desktop path migration (#22 continuation)

The entire current control-tree `new ui/` subtree is moved to `desktop-ui/` at the same directory depth to preserve relative imports. CMake, CI, C++ web integration, dashboard routing, packaging, smoke launch, developer commands, tests and navigation were updated using current versions rather than reverting them to the historical proposal. The plan's pinned product still has the old path; do not update its assignment scope until the integrated product migration. The final `apps/` grouping requires a separate depth-aware migration, since relative fixture, Vite and native paths must move together. This candidate is not an accepted product and must pass all active path checks, native packaging and full application launch.
