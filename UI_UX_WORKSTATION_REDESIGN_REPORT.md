# SZM Forge Pro — UI/UX & Ergonomic Theme Redesign Report

**Date:** December 2026  
**Branch:** `arena/d1bde831-szm-forge`  
**Target Users:** Professional Mechanical, CAE, Mechatronics & Manufacturing Engineers (8–12h Daily Workstation Sessions)

---

## 1. Executive Summary & Core Objective

The legacy dark UI relied on a pitch-black background (`#0a0a0f`), high-saturation neon cyan/magenta/green accents (`#00d4ff`, `#00ff88`, `#8844ff`), glowing text/border shadows, blurred glassmorphism overlays, and micro-sized (`7px–9px`) low-contrast labels. For professional engineers working multi-hour CAD/FEA shifts, that combination caused halation/eye fatigue, squinting on numeric tables, and slow multi-click navigation.

This redesign replaces that styling and shell with **SZM Forge Pro Workstation**—synthesizing the exact visual, ergonomic, and keyboard-first patterns approved across the 8 workstation previews:

1. **Zero-Fatigue Dual Ergonomic Themes:** **Workstation Slate (Dark)** and **Precision Daylight (Light)** with calibrated surface contrast, zero neon glow, and synchronized C++ `UIThemeManager` colors.
2. **Blazingly Fast Keyboard-First UX:** Global **`Ctrl+K` Fuzzy Command Palette**, viewport **`S`-Key Quick Tool Menu**, single-key render/panel shortcuts (`V`, `W`, `P`, `T`, `X`, `G`, `F`, `[`, `]`, `F5`, `Ctrl+D`, `Alt+1..0`, `Alt+T`), and zero splash-screen delay.
3. **High-Density CAD/CAE Data Architecture:** 40px left **Activity Rail**, two-tier **Breadcrumb + Contextual Engineering Ribbon**, filterable **Model Tree** with visibility toggles, 3-tab **Property / Equations / BOM Inspector** with `tabular-nums` monospace alignment and explicit physical units, **Split Comparative Viewport** with scientific **Von Mises / Thermal Colorbars**, and a 5-tab **Engineering Inspector** (*Results, Loads, Telemetry, Co-Pilot, Solver*).

---

## 2. Ergonomic Color System (Slate & Daylight)

| Token / Role | Legacy UI | Workstation Slate (Default Dark) | Precision Daylight (Light Mode) |
| :--- | :--- | :--- | :--- |
| **Canvas / Base (`--color-forge-black`)** | `#0a0a0f` (Pitch black — halation) | `#181b20` (Calibrated neutral graphite) | `#f3f5f8` (Low-glare technical alabaster) |
| **Header / Chrome (`--color-forge-dark`)** | `#0d0d14` | `#1d2128` | `#ebeef3` |
| **Docked Panels (`--color-forge-panel`)** | `#111118` + `blur(12px)` | `#1f232b` (Crisp solid surface, zero blur) | `#ffffff` |
| **Inputs / Cards (`--color-forge-surface`)** | `#16161f` | `#262b35` | `#f1f4f9` |
| **1px Borders (`--color-forge-border`)** | `#1e1e2a` | `#323844` | `#d5dbe3` |
| **Primary Text (`--color-forge-text`)** | `#e8e8f0` | `#e6eaf0` (WCAG AA+ crisp legibility) | `#14181f` |
| **Secondary Labels (`--color-forge-text-dim`)** | `#8888a0` | `#a0a8b8` | `#475061` |
| **Primary Accent (`--color-forge-accent`)** | `#00d4ff` (Neon cyan + glow) | `#3b82f6` (Calm Precision Cobalt, no glow) | `#2563eb` (Precision Cobalt) |
| **Semantic Pass / Warn / Fail** | Neon `#00ff88` / `#ffcc00` / `#ff3355` | Muted `#22c55e` / `#f59e0b` / `#ef4444` | `#16a34a` / `#d97706` / `#dc2626` |

---

## 3. Architectural & Component Changes

### A. Frontend Workstation (`new ui/`)
- **`new ui/src/index.css`**: Replaced neon theme tokens, glowing `box-shadow` / `text-shadow` utilities, and blurred `.glass-panel` rules with calibrated Workstation Slate & Precision Daylight CSS custom properties, `.kbd-badge` keycap styling, `.cad-viewport-bg` studio gradients, and global `font-variant-numeric: tabular-nums` for engineering tables and inputs.
- **`new ui/src/store/ThemeContext.tsx` & `new ui/src/App.tsx`**: Added persistent `colorScheme` (`'slate' | 'daylight'`) alongside `activeTheme`, dynamically toggling `slate-theme` / `daylight-theme` classes across the document root.
- **`new ui/src/store/ForgeStoreContext.tsx`**:
  - Defaulted startup workspace to `'engineering'` (3D CAD Workbench) and collapsed the session log drawer by default for maximum 3D viewport real estate.
  - Added workstation state for `showLeftPanel`, `snapEnabled`, `compareMode`, `compareRenderMode`, `unitSystem` (`mm-kg-s` / `m-kg-s` / `in-lb-s`), and `commandPaletteOpen`.
- **`new ui/src/components/ActivityRail.tsx`** *(New)*: Far-left `40px` vertical icon rail providing 1-click workspace switching (`Alt+1` through `Alt+0`), `Ctrl+K` launcher, 1-click Slate/Daylight theme toggle (`Alt+T`), and Settings trigger.
- **`new ui/src/components/CommandPalette.tsx`** *(New)*: Keyboard-driven fuzzy command dispatcher (`Ctrl+K`) indexing workspaces, solver execution (`F5`), render modes, CAD assembly presets, split-viewport comparison (`Ctrl+D`), dock toggles (`[` / `]`), unit cycling, and OpenUSD export.
- **`new ui/src/components/TopCommandBar.tsx`**: Redesigned into a crisp two-row desktop CAD/CAE header + contextual ribbon:
  - **Row 1 (`34px`):** Brand badge, project/workspace breadcrumb, centered `Ctrl+K` search trigger, clickable unit badge, left/right dock toggles, layout presets, Daylight/Slate switcher, notifications, and settings.
  - **Row 2 (`38px`):** `IMPORT / ADD`, accessible module dropdowns (`CREATION MODULES`, `EXECUTION`, `TOOLS & AI`), quick CAD tools (`Sketch/Extrude [E]`, `Mate [M]`, `Section [X]`, `Measure`), segmented shading bar (`Shaded+Edges`, `Wireframe`, `Stress`, `Thermal`, `Section/X-Ray`, `Electric`, `Raytraced`), `Compare` split-view toggle, `Export USD`, and primary cobalt `Solve FEA [F5]` CTA.
- **`new ui/src/components/ViewportShell.tsx`, `ViewportThree.tsx`, `Viewport3D.tsx`**:
  - Neutral studio lighting and theme-synchronized 3D/2D grids (removed cyan directional light tint and `#0a0a0f` black fill).
  - Top-left live solids/units/load HUD badge; top-right camera orientation presets (`ISO`, `TOP`, `FRONT`, `RIGHT`) + `3D CAD / 2D ISO` switcher.
  - Scientific vertical **Von Mises (`MPa`) & Temperature (`°C`) Colorbar** when viewing stress or thermal contours.
  - **Split Comparative Viewport** (`Load Case A` vs `Load Case B`) and **`S`-Key Cursor Quick Tool Menu**.
- **`new ui/src/components/ProjectHierarchy.tsx`**: Upgraded to `MODEL TREE` with live search filter, support for STEP/STL `bodyParts`, structural `members`, and `Constraints / Mates`, component visibility toggles, quick-load assembly empty state, and `Parts / Mates / DOF` footer.
- **`new ui/src/components/PropertyInspector.tsx`**: Upgraded into a 3-tab bottom-left dock (**Properties · Equations · BOM**) with right-aligned `tabular-nums` values, dedicated unit columns, live editable parametric equations, and automatic Bill of Materials mass rollup.
- **`new ui/src/components/AnalysisPanel.tsx`**: Upgraded into a 5-tab right dock (**Results · Loads · Telemetry · Co-Pilot · Solver**) featuring `Min FOS`, `Peak σ (VM)`, and `Max Util` KPI cards, component utilization progress bars, interactive static load slider + limit sweep matrix, and quantitative AI insight cards.
- **`new ui/src/components/DigitalTwinDashboard.tsx`, `SimulationWorkspace.tsx`, `FleetCommand.tsx`, `ResultsViewer.tsx`, `CommandCenterWorkspace.tsx`, `TimelineBar.tsx`, `SettingsPanel.tsx`**: Harmonized typography, fixed template-string interpolation bugs (`${machine.name}` rendering literal `$`), updated chart/canvas colors to Workstation Slate, and wired Slate/Daylight selectors in Settings.

### B. Native C++ Desktop Theme Synchronization (`src/UI/`)
- **`src/UI/UIThemeManager.cpp`**: Updated `ApplyDarkTheme()`, `ApplyLightTheme()`, and `ApplyEngineeringTheme()` to use the exact calibrated **Workstation Slate** (`#181B20`, `#1F232B`, `#262B35`, `#323844`, `#3B82F6`) and **Precision Daylight** (`#F3F5F8`, `#FFFFFF`, `#D5DBE3`, `#2563EB`) palettes.

---

## 4. Professional Keyboard Shortcut Reference

| Shortcut | Engineering Action |
| :--- | :--- |
| **`Ctrl + K`** | Open Global Fuzzy Command Palette |
| **`F5`** | Run Structural / Multiphysics FEA Solver |
| **`S`** *(in viewport)* | Toggle Cursor Quick Engineering Tool Menu |
| **`V` / `W` / `P` / `T` / `X`** | Switch Render Mode: Shaded / Wireframe / Peak Stress / Thermal / Section X-Ray |
| **`Ctrl + D`** | Toggle Dual-Viewport Comparative Mode (Primary vs Thermal/Stress) |
| **`[` / `]`** | Collapse / Expand Left Model Tree Dock or Right Engineering Inspector Dock |
| **`G` / `F`** | Toggle Reference Grid / Fit Model Zoom (`100%`) |
| **`Alt + 1 … Alt + 0`** | Instant 1-Keystroke Switch Across Core Engineering Workspaces |
| **`Alt + T`** | Toggle Workstation Slate (Dark) ↔ Precision Daylight (Light) |
| **`Ctrl + I` / `Ctrl + ,`** | Open CAD Import Dialog (`.step`, `.stl`, `.dxf`) / Open Settings |

---

## 5. Verification Summary

- **Unit & Integration Test Suite (`vitest`):** `16 passed` test files (`85 passed` tests), including new tests in `new ui/src/components/CommandPalette.test.tsx` covering keyboard command execution, ActivityRail 1-click switching, and Slate/Daylight theme toggling, while preserving all honesty/persistence/CAD-import tests.
- **Production Bundle (`vite build`):** Clean TypeScript/Vite single-file build (`new ui/dist/index.html`) ready for both standalone web deployment and C++ `ReactUIManager` desktop embedding.
