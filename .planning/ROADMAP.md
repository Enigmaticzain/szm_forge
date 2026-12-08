---
project: szm_forge
digital_twin_simulation: true
phases:
  - id: 01-visualization
    name: Interactive 3D Visualization & Isometric Environment
    goal: Operational interactive 3D environment with isometric/perspective camera, component selection, scene graph
    status: planning
    depends_on: []
  - id: 02-physics-integration
    name: Physics & Mechanical Simulation Integration
    goal: Verified physics behavior against C++20 KinematicSolver/SimulationEngine; controls; telemetry
    status: planning
    depends_on: [01-visualization]
  - id: 03-digital-twin-pipeline
    name: Digital-Twin Data Pipeline & API Integration
    goal: Working digital-twin integration using documented simulated source; real-time parameter controls
    status: planning
    depends_on: [01-visualization, 02-physics-integration]
  - id: 04-virtual-workshop-arvr
    name: Virtual Workshop (AR/VR) Foundation
    goal: Engineer can lay out a workshop, issue machines/tools/materials, test them like a real bay, in desktop + WebXR
    status: partial
    depends_on: [01-visualization]
    delivered:
      - Procedural Three.js workshop + 22-SKU store room (catalogue data)
      - Collision-aware place / drag / rotate layout with session persistence
      - Deterministic acceptance-test engine (run-in, ISO 10791, thermal, overload)
      - WebXR VR/AR sessions + Simulated HMD rehearsal + desktop orbit
      - Optional FastAPI mirror (/api/workshop/*) with identical engine
    next:
      - Hand tracking and two-handed manipulation
      - STEP/STL import of parts into the workshop
      - Multi-user shared workshop over WebSockets
      - Digital-twin telemetry ingest from the IoT bridge
      - Layout collision + reachability analysis
      - USD / Omniverse export of the workshop scene
constraints:
  - C++20 backend authoritative
  - Rapier not added without measured gap
  - All telemetry simulated/documented only
  - Preserve 58 unstaged files
  - Performance target 60 FPS (verified, not assumed)
  - No destructive git operations without approval
---
