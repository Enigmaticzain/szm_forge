# Product requirement coverage

[Directive §17](../../reports/ops-planning-2027/DIRECTIVE.md) lists 259 items in 15 domains. The initial audit identified 219 representative matches, 29 partial cases and 11 missing controls. The compiler now binds all 40 additions below to existing scoped worker assignments. These are planning requirements. A mapping alone establishes no product maturity or qualification.

Look up a case using `python3 -B scripts/plan.py --annual find W02-01` with the desired identifier. Each row gives an entry point into the ten-stage sequence. For component families this can be a sizing or behavior test. A complete supplier catalog still requires the identity, applicability and rights controls of week 3. Bold IDs add mandatory checks to individual stages in the canonical library. Keep those checks during regeneration. For report-only assignments require existing evidence or return to the responsible implementation owner. Missing devices, licensed input or measurements keep the corresponding qualification open.

## A. Core engineering platform

| Directive item | Annual case and engineering control |
|---|---|
| Application architecture | W01-18 · Extension transactions — **71.018** Extension transactions cover one boundary. Trace a plate edit through both editors and reject an incompatible service version. |
| Shared engineering project model | W01-01 · Project lineage |
| Stable identifiers | W01-02 · Occurrence identity |
| Units and coordinate systems | W01-04 · Quantity entry, W01-05 · Coordinate lineage |
| Parametric dependencies | W01-07 · Dependency inspection |
| Change propagation | W01-09 · Incremental rebuild |
| Transactions | W01-10 · Atomic edits |
| Undo and redo | W01-11 · Branching undo |
| Versioned persistence | W01-13 · Schema migration |
| Migration | W01-13 · Schema migration |
| Recovery and autosave | W04-07 · Recovery journal, W04-08 · Autosave rotation |
| Extensibility | W01-18 · Extension transactions |
| Resource management | W01-20 · Cache pressure |
| Plugin boundaries | W51-13 · Extension trust review |
| Engineering provenance | W01-17 · Calculation provenance |

## B. Professional CAD

| Directive item | Annual case and engineering control |
|---|---|
| Sketching | W05-01 · Planar datum sketch |
| Dimensions | W05-12 · Signed angular dimension |
| Geometric constraints | W05-03 · Coincident point constraint |
| Parametric features | W05-13 · Dimension expressions |
| Extrusion | W06-01 · Symmetric pad |
| Revolving | W06-04 · Annular revolve |
| Sweeping | W06-06 · Pipe sweep |
| Lofting | W06-08 · Conical loft |
| Fillets | W06-09 · Corner rounding |
| Chamfers | W06-10 · Unequal chamfer |
| Shell operations | W06-11 · Open shell |
| Draft operations | W06-12 · Mold draft |
| Patterns | W06-13 · Linear feature pattern |
| Boolean operations | W06-16 · Solid fusion |
| NURBS and surface modeling | W07-13 · Rational arc editing, W07-14 · Spline knot insertion, W07-16 · Trimmed surface holes — **132.014** Rational curves and trims cover part of the surface problem. Refine a rational cylinder surface in both directions and bound radial drift below 1 μm. |
| Reference geometry | W07-17 · Datum plane regeneration |
| Direct editing | W07-07 · Direct face offset |
| Feature history | W07-04 · History insertion |
| Topological stability | W07-02 · Split-face remapping |
| Geometric diagnostics | W07-11 · Nonmanifold diagnosis |
| Import and export | W08-01 · STEP solid exchange |
| Technical drawings | W40-01 · Orthographic projection layout |
| Tolerancing | W08-17 · Limits drawing |

## C. Mechanical component library

| Directive item | Annual case and engineering control |
|---|---|
| Fasteners | W02-01 · Thread designation |
| Bearings | W09-07 · Bearing envelope search |
| Gears | W10-01 · Spur pitch circles |
| Shafts | W09-01 · Stepped shaft profile |
| Couplings | W09-18 · Coupling angular offset — **152.018** Alignment alone omits coupling selection. Match a 20 mm bore hub to a shaft and reject excess torque. |
| Springs | W35-08 · Spring motion ratio — **417.008** Motion ratio lacks a spring part. Add a helical spring with 10 N/mm rate and verify 50 N at 5 mm before coil bind. |
| Belts and pulleys | W43-01 · Belt transport coordinate, W43-02 · Pulley speed conversion — **499.002** Conveyor kinematics omit belt selection. Match a 5 mm pitch belt to a 20 tooth pulley and verify 100 mm travel per turn. |
| Chains and sprockets | **497.001** Chain pitch closure. Gear contact and conveyor belts omit discrete rollers. Fit a 12.7 mm chain to a 20 tooth sprocket and require 254 mm advance per turn. Reject unequal pitches. |
| Seals | W09-16 · Radial lip interference |
| Structural members | **213.004** Structural section family. Beam stress cases lack reusable stock. Catalog a 40×20×2 mm sharp rectangular tube and recover 224 mm² area. Reject collapsed inner wall. |
| Motors | W22-03 · Motor torque speed map |
| Pumps | W18-07 · Pump operating intersection |
| Fans | W20-06 · Fan pressure jump |
| Valves | W18-11 · Nonreturn valve state |
| Pipes | W18-01 · Pipe connectivity extraction |
| Hydraulic components | W18-13 · Cylinder thrust envelope |
| Pneumatic components | W48-14 · Pneumatic clamp force |
| Sensors | W36-01 · Sensor mount registration |
| Actuators | W18-14 · Actuator flow synchronization |
| Electrical components | W22-01 · DC network operating point |
| Manufacturing components | W42-04 · Internal corner feasibility — **489.004** Cutter feasibility lacks a tool record. Persist cutter reach and reject a 20 mm tool for a 25 mm blind operation. |
| Additional families discovered through research | **182.019** Research intake. Add a researched gripper family with source revision, jaw span and rights. Reject a 60 mm object at 50 mm rated opening. |

## D. Assembly engineering

| Directive item | Annual case and engineering control |
|---|---|
| Mates | W11-02 · Concentric mate |
| Joints | W11-05 · Revolute joint |
| Degrees of freedom | W11-12 · Constraint redundancy |
| Kinematic constraints | W11-09 · Gear mate closure |
| Interference detection | W11-14 · Contact classification |
| Contact | W15-15 · Unilateral stop contact |
| Motion analysis | W12-01 · Link frame chain |
| Tolerance stacks | W11-16 · Worst-case stack |
| Fastener compatibility | W02-13 · Mate compatibility |
| Assembly sequencing | W11-20 · Assembly order constraints |
| Serviceability | W09-20 · Shaft service path |
| Exploded views | W11-19 · Exploded sequence |
| Mass properties | W08-12 · Composite centroid |
| Bill of materials | W11-18 · Nested bill of materials |

## E. Mathematics and numerical computing

| Directive item | Annual case and engineering control |
|---|---|
| Unit-aware quantities | W01-04 · Quantity entry |
| Linear algebra | W14-01 · Scaled linear solve |
| Nonlinear systems | W14-05 · Nonlinear system continuation |
| Differential equations | W14-07 · Runge–Kutta stepping |
| Numerical integration | W14-06 · Adaptive quadrature |
| Root finding | W14-04 · Bracketed root solver |
| Optimization | W32-04 · Constrained allocation |
| Interpolation | W14-11 · Monotone interpolation |
| Probability | W33-07 · First order reliability estimate |
| Statistical analysis | W25-06 · Replicate variance partition |
| Uncertainty propagation | W33-03 · Correlated response uncertainty |
| Sensitivity analysis | W33-10 · Local elasticity ranking |
| Numerical conditioning | W14-02 · Condition diagnostic |
| Convergence | W14-19 · Grid convergence estimator |
| Error estimation | W24-16 · Time refinement estimator |

## F. Engineering physics

| Directive item | Annual case and engineering control |
|---|---|
| Statics | W09-10 · Bearing reaction split |
| Dynamics | W22-16 · Rotor acceleration trajectory |
| Kinematics | W12-02 · Inverse arm branches |
| Rigid bodies | W08-13 · Parallel-axis transfer |
| Flexible bodies | W15-04 · Cantilever flexure — **215.004** Beam flexure leaves flexible motion open. Compare a flexible link against its rigid limit as EI increases. |
| Contact and friction | W15-15 · Unilateral stop contact, W15-16 · Coulomb slip threshold |
| Stress and strain | W15-11 · Plane stress patch |
| Elasticity | W16-01 · Elastic constant derivation |
| Plasticity | W16-05 · Plastic return mapping |
| Buckling | W15-17 · Euler column stability |
| Fracture | W16-06 · Notch fracture screen |
| Fatigue | W16-09 · Cumulative damage |
| Vibration | W17-05 · Log decrement fit |
| Modal analysis | W17-10 · Coupled modes |
| Thermal conduction | W19-01 · Composite slab conduction |
| Convection | W19-06 · Convection boundary fitting |
| Radiation | W19-07 · Enclosure radiation exchange |
| Fluid mechanics | W18-03 · Viscous capillary solver |
| Aerodynamics | W20-13 · Diffuser pressure recovery |
| Heat transfer | W21-01 · Counterflow thermal duty |
| Acoustics | **237.017** Acoustic pressure level. Vibration spectra lack a pressure reference. For air use 20 μPa RMS reference and verify 0.2 Pa gives 80 dB within 0.01. Reject missing reference. |
| Electrical and electromagnetic effects | W22-01 · DC network operating point, W22-07 · Magnet torque component |
| Hydraulics | W18-15 · Hydraulic compliance transient |
| Pneumatics | W48-14 · Pneumatic clamp force — **550.014** Static clamp force excludes gas dynamics. Test isothermal trapped air doubling absolute pressure at half volume. |
| Multiphysics interactions | W23-03 · Algebraic loop iteration |

## G. Materials, chemistry and metallurgy

| Directive item | Annual case and engineering control |
|---|---|
| Material definitions | W03-06 · Material condition key |
| Property databases | W03-20 · Catalogue delta import |
| Temperature dependence | W03-09 · Temperature interpolation |
| Anisotropy | W03-10 · Material axis mapping |
| Composite materials | W16-18 · Composite stiffness bounds |
| Heat treatment | W16-16 · Heat cycle compliance |
| Surface conditions | W03-13 · Surface texture metadata |
| Wear | W16-11 · Wear volume estimate |
| Corrosion | W16-12 · Uniform corrosion loss |
| Creep | W16-10 · Steady creep |
| Material fatigue | W16-08 · Fatigue curve lookup |
| Phase behavior | W16-13 · Phase fraction lever rule |
| Material selection | W16-20 · Material selection frontier |
| Environmental degradation | W03-15 · Corrosion exposure envelope |
| Failure mechanisms | W16-07 · Paris growth increment |
| Manufacturing-dependent properties | W03-11 · Process traceability — **90.011** Batch identity alone cannot assign strength. Compare matched annealed and hardened coupons and block transfer across processes. |

## H. Engineering AI

| Directive item | Annual case and engineering control |
|---|---|
| Natural language requirements | W29-01 · Requirement slot extraction |
| Engineering knowledge retrieval | W27-02 · Assembly graph retrieval |
| Model and revision awareness | W27-01 · Revision scoped indexing |
| Text-to-CAD | W29-20 · Parametric language replay |
| Sketch-to-CAD | W29-11 · Sketch profile closure — **356.011** Polyline closure lacks sketch recognition. Recover four constrained edges from a scaled scan and request confirmation for a missing corner. |
| Drawing interpretation | W29-13 · Drawing tolerance extraction |
| Image-assisted component recognition | **358.012** Visual part recognition. Image scaling cannot identify a component. Evaluate owned held-out bearing and gear images by family and abstain on an unseen seal. |
| Assembly generation | W29-17 · Assembly mate intent — **357.017** Mate intent assumes existing parts. Generate two occurrences from a shaft and bearing request, then reject a missing seat. |
| Engineering calculations | W29-19 · CAD measurement feedback |
| Tool selection | W28-03 · Tool capability discovery |
| Simulation preparation | W28-17 · Simulation prerequisite gate |
| Result interpretation | W49-17 · Assistant evidence regression — **564.017** Torque retrieval lacks solver interpretation. Require abstention on a stale or unconverged stress field. |
| Design optimization | W32-15 · Surrogate acquisition score |
| Failure diagnosis | W39-06 · Fault hypothesis comparison — **461.006** Hypothesis comparison lacks grounded AI diagnosis. Cite the sensor window and withhold a cause when two faults explain the same order peak. |
| Alternative generation | W32-06 · Pareto front extraction — **389.006** Pareto filtering needs generated proposals. Produce two distinct feasible variants and prove each by deterministic replay. |
| Evidence citation | W27-20 · Citation roundtrip export |
| Engineering uncertainty | W34-07 · Split conformal intervals |
| Permissioned actions | W28-07 · Approval scope binding |
| Model evaluation | W30-16 · Paired model comparison |
| Local inference | W31-01 · Local model preflight |
| Optional advanced compute | W31-18 · Compute quota enforcement — **382.018** Local quota checks omit accelerator handoff. Dry-run a consented job manifest against a simulated accelerator, reject excess spend and verify checkpoint portability. |

## I. Simulation environment

| Directive item | Annual case and engineering control |
|---|---|
| Gravity | W15-13 · Gravity body load |
| Ambient conditions | W21-18 · Altitude cooling derate |
| Temperature profiles | W21-16 · Segmented radiator distribution |
| Pressure | W20-11 · Pressure correction gauge |
| Humidity where applicable | **264.012** Moist air boundary. Thermal and pressure cases omit humidity. Verify 50% RH at 2 kPa saturation gives 1 kPa vapor partial pressure. Reject RH above 100% in the unsaturated model. |
| Wind | W21-11 · Vehicle ram air — **274.011** Ram pressure excludes crosswind. Combine orthogonal 3 and 4 m/s velocity vectors and recover 5 m/s relative speed. |
| Fluid and surrounding media | W21-07 · Coolant mixture lookup |
| Mechanical loads | W15-05 · Distributed beam loading |
| Duty cycles | W22-20 · Drive cycle RMS load |
| Boundary conditions | W19-06 · Convection boundary fitting |
| Contact conditions | W15-15 · Unilateral stop contact |
| Transient events | W24-08 · Event localization |
| Coupled experiments | W23-10 · Hydraulic piston coupling |
| Virtual sensors | W43-07 · Photoeye dwell simulation |
| Result recording | W52-10 · Saved experiment reproducibility |
| Experiment comparison | W25-05 · Paired experiment comparison |

## J. Manufacturing readiness

| Directive item | Annual case and engineering control |
|---|---|
| Design for manufacturing | W42-07 · Thin wall screening |
| Design for assembly | W13-15 · Access tool envelope |
| Machining accessibility | W42-03 · Cutter accessibility cone |
| Additive manufacturing assessment | W42-11 · Build orientation support map |
| Sheet metal workflows | W42-08 · Sheet bend development |
| Casting feasibility | W42-10 · Draft angle analysis — **491.010** Draft screening leaves casting fill open. Reject a sealed cavity with no connected inlet in a simplified mold graph. |
| Tolerance analysis | W41-04 · Signed stack extremes |
| GD&T | W41-13 · Diametric position check |
| Surface requirements | W03-13 · Surface texture metadata |
| Technical drawings | W40-19 · Vector plot export |
| Bills of materials | W11-18 · Nested bill of materials |
| Manufacturing process selection | W42-18 · Batch route break-even |
| Cost estimation | W42-18 · Batch route break-even |
| Process simulation | W43-14 · Finite buffer event solver |
| Inspection planning | W41-18 · Inspection route optimization |
| Traceability | W43-18 · Batch genealogy tracing |
| Interoperability with manufacturing tools | W42-20 · Process traveler export — **493.020** Traveler export requires a second tool. Import neutral setup records independently and verify two datum frames without machine commands. |

## K. Reliability and service life

| Directive item | Annual case and engineering control |
|---|---|
| Load histories | W38-01 · Duty cycle segmentation |
| Fatigue damage | W38-07 · Cumulative fatigue ledger |
| Wear estimation | W38-10 · Sliding wear estimate |
| Degradation models | W38-12 · Lubricant condition trend |
| Remaining useful life | W38-13 · Remaining duty projection |
| Reliability distributions | W38-15 · Weibull maintenance percentile |
| Failure mode analysis | W39-09 · Failure mode register |
| Inspection intervals | W39-11 · Inspection interval planner |
| Maintenance planning | W39-12 · Maintenance window allocator |
| Sensitivity to operating conditions | W38-17 · Life sensitivity ranking |
| Model limitations | W38-18 · Uncertainty envelope for life |
| Validation against measured evidence | W38-20 · Failure backtest calibration — **455.020** Backtest numbers lack measured provenance. Require calibrated held-out events and uncertainty before physical validation. |

## L. Digital twins

| Directive item | Annual case and engineering control |
|---|---|
| Physical asset identity | W38-19 · Replacement lineage |
| Sensor metadata | W37-01 · Calibration certificate binding |
| Data ingestion | W36-02 · Channel schema import |
| Time synchronization | W36-05 · Clock drift compensation |
| Telemetry recording | W36-17 · Chunked acquisition archive |
| Historical replay | W36-18 · Replay speed control |
| Live state comparison | W37-16 · Residual comparison panel — **439.016** Replay comparison leaves live latency open. Compare timestamped read-only observations and suppress expired state. |
| Calibration | W37-02 · Linear voltage calibration |
| Residual analysis | W37-13 · Innovation consistency gate |
| Fault identification | W39-06 · Fault hypothesis comparison |
| Model updating | W37-18 · Bounded parameter adaptation |
| Prediction | W37-11 · Twin state prediction |
| Maintenance support | W39-14 · Work order evidence |
| Secure read-only hardware interfaces | **428.002** Read-only device adapter. Stream replay lacks transport permissions. Use a simulated serial endpoint with two measurements and demonstrate zero write calls on retries. |
| Simulated telemetry fallback | W36-18 · Replay speed control — **434.018** Replay lacks failover. Disconnect an input and visibly switch to synthetic data with separate history. |

## M. Visualization and user experience

| Directive item | Annual case and engineering control |
|---|---|
| Professional engineering workspace | W44-20 · Viewport resource recovery — **514.020** Context recovery omits layout continuity. Save a split model and drawing workspace and restore both selections after restart. |
| High-quality real-time graphics | W44-06 · Projected detail selection |
| Technical visualization | W44-15 · Dynamic section caps |
| Selection and precision manipulation | W44-12 · Instance picking, W45-13 · Constraint-aware immersive drag |
| Section views | W40-03 · Section cut topology |
| Measurement tools | W08-10 · Cylinder fit measurement |
| Transparent inspection | W44-16 · Transparency composition |
| Exploded assemblies | W44-14 · Exploded assembly view |
| Scientific result visualization | W44-17 · Stress field overlay |
| Interactive plots | W36-19 · Synchronized timeline seek — **431.019** Seeking lacks linked chart manipulation. Brush a 2 s signal interval and reconcile visible extrema against raw samples. |
| Large assembly management | W44-01 · Shared mesh instancing |
| Accessible navigation | **511.013** Accessible navigation. Scene picking lacks a focus model. Traverse a nested assembly by keyboard and screen reader and verify announced occurrence names. |
| Custom workspaces | W44-19 · Saved camera tour — **514.019** Camera tours omit workspace layouts. Restore two named panel layouts without losing unsaved edits. |
| Keyboard workflows | **112.012** Keyboard editing. Controller input lacks shortcut parity. Dimension, cancel and undo using only keys and verify no extra revision. |
| Undoable actions | W01-11 · Branching undo |
| Error explanation | W01-08 · Cycle isolation |
| Interactive tutorials | W52-15 · Offline user tutorial |

## N. AR and VR

| Directive item | Annual case and engineering control |
|---|---|
| Immersive assembly inspection | W45-15 · Immersive clearance probe |
| True-scale visualization | W45-02 · Metre scene bridge |
| Spatial measurement | W45-14 · Virtual ruler uncertainty |
| Controller interaction | W45-10 · Controller ray selection |
| Anchoring | W45-07 · World anchor persistence |
| Multi-scale component exploration | W45-08 · Tabletop scale mode |
| Virtual assembly | W45-13 · Constraint-aware immersive drag — **521.013** Dragging lacks assembly commitment. Preview and confirm a shaft mate in immersive mode and verify its axis on desktop. |
| Maintenance visualization | W45-18 · Immersive part annotations — **523.018** Annotations lack ordered service instructions. Highlight a retained cover and prevent a removal preview until fasteners are released. |
| Simulation playback | **523.014** Immersive result timeline. Static overlays lack XR time registration. Scrub two saved states and refuse a field from an earlier revision. |
| Performance measurement | W45-19 · XR frame pacing |
| Physical-device calibration | W45-09 · Floor alignment — **558.004** Floor alignment alone cannot verify metric scale. On approved hardware compare a surveyed 1 m bar against a predeclared uncertainty budget and invalidate calibration after tracking loss. |
| Tracking failure recovery | W45-06 · Tracking loss recovery |

## O. Collaboration and product reliability

| Directive item | Annual case and engineering control |
|---|---|
| Project revision history | W01-01 · Project lineage |
| Sharing and permissions | W04-03 · Document role matrix |
| Comments and engineering decisions | W04-01 · Review anchors, W04-02 · Decision supersession |
| Comparison between revisions | W01-03 · Revision comparison |
| Team collaboration | W04-05 · Geometry merge conflict |
| Portable projects | W51-14 · Portable project manifest |
| Offline operation | W04-04 · Offline change queue |
| Security | W51-11 · Safe archive extraction |
| Privacy | W51-08 · Diagnostic redaction |
| Dependency management | W50-03 · Runtime dependency closure — **571.003** Dependency closure lacks update policy. Stage a pinned upgrade and restore the previous lock on incompatibility. |
| Signed and traceable releases | W04-12 · Artifact attestation |
| Installation | W50-04 · Offline installation trial |
| Uninstallation | W50-10 · Clean uninstall boundary |
| Upgrade and rollback | W04-15 · Upgrade rehearsal, W04-16 · Release rollback |
| Documentation | W52-15 · Offline user tutorial |
| Performance | W50-12 · Frame latency quantiles |
| Accessibility | **599.004** Accessible application acceptance. Test installation, editing and rollback with screen reader and keyboard, requiring labeled errors and no focus traps. |
| Crash recovery | W04-07 · Recovery journal |
| Long-term compatibility | W01-14 · Forward compatibility — **74.014** Forward compatibility requires archival evidence. Reopen three schema generations and compare physical dimensions and opaque metadata. |
