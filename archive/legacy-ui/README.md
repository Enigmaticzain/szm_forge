# SZM Forge — Archived UI Versions

This folder keeps **superseded or offline-captured** user-interface material. The **desktop-ui/** React app is the primary desktop experience (May 2026); archives here are not alternate build inputs.

## Current (active) UI

| Location | Description |
|----------|-------------|
| `../../desktop-ui/` | **Primary** — Vite + React 19, Theme 1 (Classic) + Theme 2 (Modern), 3D viewport, tooltips, codes/ integration help |
| `../../src/Workshop3D/` | C++ workshop backend (parts, assemblies, simulation bridge) — still used by the engine |
| `../../src/UI/` | ImGui fallback when `SZM_NATIVE_WORKSHOP_UI=1` or React build fails |

## Archived here

| Folder | What it was |
|--------|-------------|
| `react-app_webviewer_legacy/` | Earlier React dashboard under `src/WebViewer/react-app` (replaced by `desktop-ui/`) |
| `offline_ui_snapshot/desktop-ui/` | Preserved offline UI snapshot formerly at the root `temp_offline_extract/`; includes divergent and unique work, including a `ProjectStudio.tsx` not present in the active UI at the time of comparison. It is retained for review, not promoted as the current app. |
| `imgui_native_workshop_manifest.md` | Index of native ImGui workshop panels (still in `src/` for fallback only) |

## Build flags

```bash
# Default full desktop — new React UI (both themes)
cmake -B build -DSZM_BUILD_FULL_DESKTOP=ON -DSZM_USE_REACT_WEBVIEW=ON

# Force legacy ImGui workshop
SZM_NATIVE_WORKSHOP_UI=1 ./build/SZM_Forge
```

## Dev server

```bash
cd "desktop-ui" && npm run dev
# http://localhost:3000 — loaded by desktop webview when production build is missing
```

## C++ API bridge (new)

When `./build/SZM_Forge` runs in desktop mode, the React UI polls:

- `GET http://127.0.0.1:8000/api/status`
- `GET http://127.0.0.1:8000/api/simulation/status`

Status bar shows **BACKEND LIVE** when connected; **DEMO MODE** uses mock data only.
