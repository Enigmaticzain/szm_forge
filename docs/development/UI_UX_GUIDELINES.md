# SZM Forge UI/UX guidelines

These rules are permanent repository guidance for the React engineering application in `new ui/`. They implement the product principle **Precision over decoration. Function over spectacle. Originality over imitation.**

## 1. One visual system

- Keep light and dark tokens in `new ui/src/design-system.css`. Use the `--szm-*` variables for surfaces, text, borders, status colors, spacing, typography, and control geometry.
- `new ui/src/index.css` maps existing Tailwind `forge-*` utilities to those variables. Do not reintroduce a fixed `@theme` palette in `src/legacy/index.css`; it overrides runtime light/dark changes.
- Use `BrandMark`, `PanelHeader`, and `ToolButton` for shared identity, panel headings, and compact controls. Reuse `WorkspaceLayout` and `Resizer` for docks instead of creating one-off layout implementations.
- The visual identity is SZM Forge: graphite/porcelain surfaces, copper signal color, square controls, and restrained typography. SZM AI, SZM Vitalis, and Zero — an OS by SZM share the same mark and token semantics without copying another product's branding or layout.
- Decoration must not reduce legibility or viewport space. Avoid glow, glass, decorative gradients, perpetual animation, and tiny text as default styling.

## 2. Engineering workspace behavior

- Give the active model the largest usable viewport. Left/right docks can be resized and collapsed; compact screens collapse nonessential docks without removing the model or primary actions.
- Controls must have a real action, current state, accessible name, and useful empty/error state. A button that only says “coming soon,” a fabricated progress bar, or a decorative canvas presented as measurement is not acceptable.
- Read project, occurrence, material, result, and telemetry values from their authoritative contexts or services. Label estimates and offline values distinctly. Never invent missing mesh, residual, health, load, or resource metrics.
- Preserve stable occurrence IDs, units, revision boundaries, save/reopen behavior, and existing backend/API contracts when changing presentation.
- Keyboard access is part of the workflow: visible focus, logical tab order, Escape to dismiss overlays, documented shortcuts, and arrow-key navigation for menus.

## 3. Accessibility and low-spec rendering

- Maintain readable contrast in both palettes and provide high-contrast and reduced-motion settings. Reduced motion must also stop nonessential viewport animation, not only CSS transitions.
- Use semantic buttons, labels, dialogs, tabs, and status regions. Do not rely on color alone for selection, errors, or status.
- Cap renderer pixel ratio and avoid unnecessary animation loops or dependencies on lower-specification computers. Dispose of WebGL resources and observers when views unmount.
- Test at desktop and narrow widths, with keyboard-only navigation, light/dark palettes, and reduced motion.

## 4. Architecture decisions

- `ThemeContext` owns palette, contrast, and motion preferences; components and WebGL viewports read the same state rather than maintaining independent theme copies.
- `ProjectContext` remains authoritative for authored geometry and occurrence selection. `ForgeStoreContext` owns transient workspace/dock state; `SessionEventContext` owns the real event log. Presentation components must not create a second source of truth.
- `ViewportShell` supplies shared camera/grid/zoom chrome. `ViewportThree` owns the Three.js scene and switches between perspective and orthographic isometric cameras without replacing the loaded model.
- Solver actions return an explicit result. The shell marks a run complete only after a current result is returned; unavailable services produce errors rather than simulated progress.
- Authentication distinguishes validated remote sessions from an explicitly labeled offline workspace. Offline mode has no bearer token and never claims a remote identity.

## 5. Validation and review

- Implement in the actual application; an audit or redesign document alone is not completion.
- Run the relevant unit tests, production build, and real browser interaction tests. A successful build is not evidence that a workflow works.
- Exercise major workflows through their normal entry points, including save/reopen, import/export, solver unavailable/success paths, asset rights, and responsive layouts. Inspect screenshots and browser page errors.
- Keep generated screenshots, browser binaries, test output, and large build artifacts out of Git. Record validation results and remaining environmental blockers honestly.
- Reuse existing components where appropriate. Do not add a parallel design system or a second application for the same workflow.
