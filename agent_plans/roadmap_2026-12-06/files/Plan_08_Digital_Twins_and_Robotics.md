# Plan 08 — Digital Twins and Robotics

**Priority:** P3 · **Status:** Proposed · **Depends on:** Plans 00–07.

## Outcome

A digital representation can be calibrated and synchronized with an identified physical system, and any real-world command path remains disabled until its safety and authorization model is reviewed.

## Work packages

1. Separate simulated telemetry, recorded telemetry, live read-only telemetry and control commands in the data model/UI.
2. Specify timestamped sensor records, units, source/device identity, quality flags, clock skew and retention; build playback/replay before live adapters.
3. Add protocol adapters (select only those required, e.g. MQTT/OPC UA) with authentication, least privilege, rate limits and connection-loss behavior. Never log secrets.
4. Synchronize physical and virtual state; quantify calibration error and discrepancy. Provide explicit stale/unavailable status.
5. Add robot/URDF import, frame mapping, joint/control model and virtual commissioning against a selected simulator; compare engines using target robot workloads, not feature lists.
6. Predictive maintenance must be based on validated telemetry labels and measured outcomes; report uncertainty and false-positive/negative performance.
7. Gate actuator/control features behind threat model, hardware-in-loop tests, emergency-stop/interlock design and explicit operator approval. Default to read-only.
8. Treat external assets (including SimReady) as optional, versioned and license/provenance-tracked; download only needed assets and preserve missing physical metadata as unknown.

## Acceptance criteria

- A simulated trace can be replayed deterministically with timestamps/units.
- A live sensor stream reports source, quality, latency and stale state; disconnect never masquerades as zero/normal.
- Calibration records and virtual/physical discrepancies are inspectable.
- Control mode cannot activate accidentally; an explicit reviewed profile and operator confirmation are required.
- Asset imports preserve provenance and do not invent mass, friction or joint limits.

## Risks

Unsafe physical actuation, exposed device credentials, clock drift, proprietary assets and misleading “twin” claims. Threat-model before any write-capable integration; require opt-in and audit logs.

## References / evidence

- Local: `src/DigitalTwin/`, `src/Omniverse/`; user-provided assessment says simulated telemetry was previously documented, but current behavior must be checked.
- MuJoCo docs/license: https://mujoco.org/ ; https://raw.githubusercontent.com/google-deepmind/mujoco/main/LICENSE (Apache 2.0 observed).
- OpenUSD docs: https://openusd.org/release/ ; current upstream license text at https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/dev/LICENSE.txt is Tomorrow Open Source Technology License 1.0; do not assume old Apache 2.0 terms.
- MQTT/OPC UA and all device SDK licenses/protocol conformance remain to be verified for the chosen adapter and distribution model.
