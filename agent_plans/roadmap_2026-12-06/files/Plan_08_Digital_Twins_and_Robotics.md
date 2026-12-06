# Plan 08 — Digital Twins and Robotics

**Priority:** P3 · **Status:** Proposed · **Depends on:** project identity, units, timestamps and validated model contracts; playback/read-only telemetry need not wait for manufacturing or AI.

## Outcome

A digital representation can be calibrated and synchronized with an identified physical system, and any real-world command path remains disabled until its safety and authorization model is reviewed.

## Work packages

1. Separate simulated telemetry, recorded telemetry, live read-only telemetry and control commands in the data model/UI.
2. Specify timestamped sensor records, units, source/device identity, quality flags, clock skew and retention; build playback/replay before live adapters.
3. Add protocol adapters (select only those required, e.g. MQTT/OPC UA) with authentication, least privilege, rate limits and connection-loss behavior. Never log secrets.
4. Define virtual sensors/actuators with ranges, noise, latency, units, sampling, saturation and failures; identify simulated, recorded and hardware-backed channels.
5. Synchronize virtual/physical state; add calibration, parameter provenance, state estimation and discrepancy bounds with stale/unavailable status.
6. Map assets to engineering properties, frames, joints, ports and operating conditions; inspect instance/material bindings and preserve missing metadata as unknown.
7. Add robot/URDF import, frame mapping, joints/controllers and virtual commissioning against a selected simulator, compared on target workloads.
8. Base predictive maintenance on validated labels and measured outcomes; report uncertainty and false-positive/negative performance.
9. Gate actuator/control behind protocol security review, threat model, hardware-in-loop tests, emergency stop/interlocks and operator approval. Default to read-only.
10. Keep external assets (including SimReady) optional/versioned with license/provenance; download only what is needed.

## Acceptance criteria

- A simulated trace can be replayed deterministically with timestamps/units.
- A live sensor stream reports source, quality, latency and stale state; disconnect never masquerades as zero/normal.
- Calibration records and virtual/physical discrepancies are inspectable.
- Control mode cannot activate accidentally; an explicit reviewed profile and operator confirmation are required.
- Asset imports preserve provenance and do not invent mass, friction or joint limits.
- Virtual sensor playback and virtual commissioning work without physical hardware; every stream states whether it is simulated, recorded or live.
- Calibration/state estimates include input source, uncertainty and operating envelope; read-only adapters cannot enable write commands.

## Risks

Unsafe physical actuation, exposed device credentials, clock drift, proprietary assets and misleading “twin” claims. Threat-model before any write-capable integration; require opt-in and audit logs.

## References / evidence

- Local: `src/DigitalTwin/`, `src/Omniverse/`; user-provided assessment says simulated telemetry was previously documented, but current behavior must be checked.
- MuJoCo docs/license: https://mujoco.org/ ; https://raw.githubusercontent.com/google-deepmind/mujoco/main/LICENSE (Apache 2.0 observed).
- OpenUSD docs: https://openusd.org/release/ ; current upstream license text at https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/dev/LICENSE.txt is Tomorrow Open Source Technology License 1.0; do not assume old Apache 2.0 terms.
- MQTT/OPC UA and all device SDK licenses/protocol conformance remain to be verified for the chosen adapter and distribution model.
- Time, units and port ownership: [ARCHITECTURE_CONTRACT.md](../ARCHITECTURE_CONTRACT.md); test gates: [VALIDATION_FRAMEWORK.md](../VALIDATION_FRAMEWORK.md).
