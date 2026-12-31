import { useRef, useEffect, useState, useCallback } from 'react';
import { useProject } from '../store/ProjectContext';
import type { CircuitComponentRecord, CircuitProjectRecord, MotorPart } from '../workshop/furnitureEngine';

// Component types
type ComponentType = 
  // Electrical
  | 'resistor' | 'capacitor' | 'inductor' | 'diode' | 'led' 
  | 'npn_transistor' | 'pnp_transistor' | 'opamp' | 'vcc' | 'gnd'
  // Motors
  | 'dc_motor' | 'stepper_motor' | 'servo_motor'
  // Motor Parts
  | 'stator' | 'rotor' | 'coil' | 'magnet' | 'bearing'
  // Mechanical
  | 'sprocket' | 'gear' | 'pulley' | 'shaft'
  // Chain connection
  | 'chain';

interface Component {
  id: string;
  type: ComponentType;
  x: number;
  y: number;
  rotation: number;
  value: string;
  label: string;
  selected: boolean;
  pins: { x: number; y: number; connected: boolean }[];
  // Motor specific
  rpm?: number;
  torque?: number;
  direction?: 'cw' | 'ccw';
  // Sprocket specific
  teeth?: number;
  diameter?: number;
  // Motor internals
  material?: string;
  turns?: number;
  magneticStrength?: number;
  lubricant?: string;
  // Chain connection
  chainStartId?: string;
  chainEndId?: string;
}

interface Wire {
  id: string;
  startX: number;
  startY: number;
  endX: number;
  endY: number;
  selected: boolean;
}

interface ChainConnection {
  id: string;
  startSprocketId: string;
  endSprocketId: string;
  startAngle: number;
  endAngle: number;
}

interface Tool {
  id: string;
  name: string;
  icon: string;
  shortcut: string;
  category: string;
}

type ComponentCategory = 'electrical' | 'motors' | 'motor_parts' | 'mechanical';
const CATEGORY_LABELS: Record<ComponentCategory, string> = {
  electrical: 'Electrical components',
  motors: 'Motor components',
  motor_parts: 'Motor parts',
  mechanical: 'Mechanical components',
};

const ELECTRICAL_COMPONENTS: { type: ComponentType; name: string; icon: string; defaultValue: string }[] = [
  { type: 'resistor', name: 'Resistor', icon: '⏛', defaultValue: 'Value not set' },
  { type: 'capacitor', name: 'Capacitor', icon: '⊣⊢', defaultValue: 'Value not set' },
  { type: 'inductor', name: 'Inductor', icon: '⌇', defaultValue: 'Value not set' },
  { type: 'diode', name: 'Diode', icon: '◀|', defaultValue: 'Model not set' },
  { type: 'led', name: 'LED', icon: '◐', defaultValue: 'Value not set' },
  { type: 'npn_transistor', name: 'NPN', icon: '⌁', defaultValue: 'Model not set' },
  { type: 'pnp_transistor', name: 'PNP', icon: '⌁', defaultValue: 'Model not set' },
  { type: 'opamp', name: 'Op-Amp', icon: '△', defaultValue: 'Model not set' },
  { type: 'vcc', name: 'VCC', icon: '⏊', defaultValue: 'Voltage not set' },
  { type: 'gnd', name: 'Ground', icon: '⏚', defaultValue: 'Reference not set' },
];

const MOTOR_COMPONENTS: { type: ComponentType; name: string; icon: string; defaultValue: string }[] = [
  { type: 'dc_motor', name: 'DC Motor', icon: '⚙', defaultValue: 'Voltage not set' },
  { type: 'stepper_motor', name: 'Stepper', icon: '◑', defaultValue: 'Model not set' },
  { type: 'servo_motor', name: 'Servo', icon: '◎', defaultValue: 'Model not set' },
];

const MECHANICAL_COMPONENTS: { type: ComponentType; name: string; icon: string; defaultValue: string }[] = [
  { type: 'sprocket', name: 'Sprocket', icon: '⭘', defaultValue: 'Teeth not set' },
  { type: 'gear', name: 'Gear', icon: '⚪', defaultValue: 'Teeth not set' },
  { type: 'pulley', name: 'Pulley', icon: '◯', defaultValue: 'Diameter not set' },
  { type: 'shaft', name: 'Shaft', icon: '|', defaultValue: 'Diameter not set' },
];

const MOTOR_PARTS: { type: ComponentType; name: string; icon: string; defaultValue: string }[] = [
  { type: 'stator', name: 'Stator Body', icon: 'Ⓞ', defaultValue: 'Material not set' },
  { type: 'rotor', name: 'Rotor Body', icon: '◎', defaultValue: 'Material not set' },
  { type: 'coil', name: 'Copper Coil', icon: '➿', defaultValue: 'Turns not set' },
  { type: 'magnet', name: 'Magnet', icon: '🧲', defaultValue: 'Strength not set' },
  { type: 'bearing', name: 'Bearing', icon: '⊚', defaultValue: 'Lubricant not set' },
];

const TOOLS: Tool[] = [
  { id: 'select', name: 'Select', icon: '↖', shortcut: 'V', category: 'all' },
  { id: 'wire', name: 'Wire', icon: '⤳', shortcut: 'W', category: 'electrical' },
  { id: 'chain', name: 'Chain', icon: '🔗', shortcut: 'C', category: 'mechanical' },
  { id: 'delete', name: 'Delete', icon: '✕', shortcut: 'D', category: 'all' },
  { id: 'rotate', name: 'Rotate', icon: '↻', shortcut: 'R', category: 'all' },
];

const GRID_SIZE = 20;
const MATERIAL_SUGGESTIONS = ['Copper', 'Neodymium', 'Silicon Steel', 'Steel'];
const LUBRICANT_SUGGESTIONS = ['Synthetic Oil', 'Lithium Grease'];
const MOTOR_TYPE_SET = new Set(['dc_motor', 'stepper_motor', 'servo_motor']);

export default function CircuitDesigner() {
  const { customMaterials, saveMotorProject, project } = useProject();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const lastCircuitRef = useRef<CircuitProjectRecord | null>(null);
  
  const [components, setComponents] = useState<Component[]>([]);
  const [wires, setWires] = useState<Wire[]>([]);
  const [chainConnections, setChainConnections] = useState<ChainConnection[]>([]);
  const [selectedTool, setSelectedTool] = useState<string>('select');
  const [selectedCategory, setSelectedCategory] = useState<ComponentCategory>('electrical');
  const [selectedComponent, setSelectedComponent] = useState<string | null>(null);
  const [dragging, setDragging] = useState<{ type: ComponentType; fromPalette: boolean } | null>(null);
  const [wireStart, setWireStart] = useState<{ x: number; y: number } | null>(null);
  const [chainStart, setChainStart] = useState<string | null>(null);
  const [mousePos, setMousePos] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [circuitErrors, setCircuitErrors] = useState<string[]>([]);
  const [saveStatus, setSaveStatus] = useState<string | null>(null);

  const snapToGrid = useCallback((value: number) => Math.round(value / GRID_SIZE) * GRID_SIZE, []);
  const generateId = () => Math.random().toString(36).substr(2, 9);

  // Get component pins based on type
  const getPins = (type: ComponentType): { x: number; y: number; connected: boolean }[] => {
    switch (type) {
      case 'resistor':
      case 'capacitor':
      case 'inductor':
      case 'diode':
      case 'led':
        return [
          { x: -30, y: 0, connected: false },
          { x: 30, y: 0, connected: false },
        ];
      case 'npn_transistor':
      case 'pnp_transistor':
        return [
          { x: -20, y: 0, connected: false },  // Base
          { x: 0, y: 20, connected: false },   // Collector
          { x: 0, y: -20, connected: false },   // Emitter
        ];
      case 'opamp':
        return [
          { x: -30, y: -15, connected: false },
          { x: -30, y: 15, connected: false },
          { x: 30, y: 0, connected: false },
          { x: 0, y: -25, connected: false },
          { x: 0, y: 25, connected: false },
        ];
      case 'vcc':
      case 'gnd':
        return [{ x: 0, y: 15, connected: false }];
      case 'dc_motor':
      case 'stepper_motor':
      case 'servo_motor':
        return [
          { x: -35, y: 0, connected: false },  // Negative/Motor-
          { x: 35, y: 0, connected: false },   // Positive/Motor+
        ];
      case 'coil':
        return [
          { x: -15, y: 0, connected: false },
          { x: 15, y: 0, connected: false },
        ];
      default:
        return [];
    }
  };

  const createComponent = (type: ComponentType, x: number, y: number): Component => {
    const allComps = [...ELECTRICAL_COMPONENTS, ...MOTOR_COMPONENTS, ...MOTOR_PARTS, ...MECHANICAL_COMPONENTS];
    const comp = allComps.find(c => c.type === type);
    
    
    return {
      id: generateId(),
      type,
      x: snapToGrid(x),
      y: snapToGrid(y),
      rotation: 0,
      value: comp?.defaultValue || '',
      label: `${type.toUpperCase()}_${generateId().slice(0, 3)}`,
      selected: false,
      pins: getPins(type),
      rpm: undefined,
      torque: undefined,
      direction: undefined,
      teeth: undefined,
      diameter: undefined,
      material: undefined,
      turns: undefined,
      magneticStrength: undefined,
      lubricant: undefined,
    };
  };

  const componentToRecord = (component: Component): CircuitComponentRecord => {
    const { selected: _selected, pins: _pins, ...record } = component;
    // Selection and pin hit-state are view state, not project content.
    void _selected;
    void _pins;
    return record;
  };

  const recordToComponent = (record: CircuitComponentRecord): Component => ({
    ...record,
    type: record.type as ComponentType,
    selected: false,
    pins: getPins(record.type as ComponentType),
  });

  const motorPartToRecord = (part: MotorPart): CircuitComponentRecord => ({
    id: part.id,
    type: part.type,
    x: part.x ?? 0,
    y: part.y ?? 0,
    rotation: part.rotation ?? 0,
    value: part.value ?? part.label ?? part.name ?? '',
    label: part.label ?? part.name ?? part.type,
    rpm: part.rpm,
    torque: part.torque,
    direction: part.direction,
    teeth: part.teeth,
    diameter: part.diameter,
    material: part.material,
    turns: part.turns,
    magneticStrength: part.magneticStrength,
    lubricant: part.lubricant,
    chainStartId: part.chainStartId,
    chainEndId: part.chainEndId,
  });

  // Restore authored circuit content when a project is opened or reloaded.
  // Local edits do not rewrite project.circuit until the user saves, so typing
  // and dragging cannot be overwritten by an autosave feedback loop.
  useEffect(() => {
    const motorProject = project?.furnitureType === 'motor' ? project : null;
    const legacyParts = motorProject?.motorParts;
    const legacyMotorIndex = legacyParts?.findIndex(part => MOTOR_TYPE_SET.has(part.type)) ?? -1;
    // v1 stored one project-level speed. Migrate it to the first motor (or the
    // first authored record for a parts-only legacy assembly), never to a
    // rotor/stator merely because it happened to be index zero.
    const legacyRpmIndex = legacyMotorIndex >= 0 ? legacyMotorIndex : 0;
    const saved: CircuitProjectRecord | undefined = motorProject?.circuit ?? (
      legacyParts
        ? {
            components: legacyParts.map((part, index) => ({
              ...motorPartToRecord(part),
              rpm: part.rpm ?? (index === legacyRpmIndex ? motorProject.motorRpm : undefined),
            })),
            wires: [],
            chains: [],
          }
        : undefined
    );
    if (!saved) {
      setComponents([]);
      setWires([]);
      setChainConnections([]);
      setSelectedComponent(null);
      lastCircuitRef.current = null;
      return;
    }
    if (saved === lastCircuitRef.current) return;
    lastCircuitRef.current = saved;
    setComponents(saved.components.map(recordToComponent));
    setWires(saved.wires.map(wire => ({ ...wire, selected: false })));
    setChainConnections(saved.chains.map(chain => ({ ...chain })));
    setSelectedComponent(null);
    setCircuitErrors([]);
    setSaveStatus('Restored authored circuit; analysis remains unavailable.');
  }, [project]);

  // Static chain geometry. Authored RPM is metadata, not a solver input here.
  const getChainPath = (start: Component, end: Component) => {
    const x1 = start.x, y1 = start.y;
    const x2 = end.x, y2 = end.y;
    const dx = x2 - x1, dy = y2 - y1;
    const angle = Math.atan2(dy, dx);
    const offset = 20;
    const midX = (x1 + x2) / 2 + Math.cos(angle + Math.PI / 2) * offset;
    const midY = (y1 + y2) / 2 + Math.sin(angle + Math.PI / 2) * offset;
    return {
      points: [
        { x: x1, y: y1 },
        { x: midX, y: midY },
        { x: x2, y: y2 },
      ],
    };
  };

  const drawUnsetMechanical = (ctx: CanvasRenderingContext2D, comp: Component, message: string) => {
    ctx.save();
    ctx.translate(comp.x, comp.y);
    ctx.rotate((comp.rotation * Math.PI) / 180);
    ctx.strokeStyle = '#ffb020';
    ctx.fillStyle = '#ffb020';
    ctx.lineWidth = 2;
    ctx.setLineDash([5, 4]);
    ctx.beginPath();
    ctx.arc(0, 0, 28, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.font = '9px monospace';
    ctx.textAlign = 'center';
    ctx.fillText(message, 0, 48);
    ctx.restore();
  };

  // Draw sprocket with teeth. Missing dimensions remain visible as an
  // explicitly unset schematic instead of disappearing from the canvas.
  const drawSprocket = (ctx: CanvasRenderingContext2D, comp: Component, _time: number, isSelected: boolean) => {
    const { x, y, rotation } = comp;
    const teeth = comp.teeth;
    if (typeof teeth !== 'number' || !Number.isFinite(teeth) || teeth <= 0) {
      drawUnsetMechanical(ctx, comp, 'TEETH NOT SET');
      return;
    }
    const radius = 30 + teeth * 0.5;
    
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate((rotation * Math.PI) / 180);
    
    // Selection glow
    if (isSelected) {
      ctx.shadowColor = 'rgba(0, 238, 255, 0.6)';
      ctx.shadowBlur = 20;
    }

    // Draw teeth
    ctx.fillStyle = '#00c2ff20';
    ctx.strokeStyle = '#00c2ff';
    ctx.lineWidth = 2;
    
    for (let i = 0; i < teeth; i++) {
      const angle = (i / teeth) * Math.PI * 2;
      const innerR = radius - 8;
      const outerR = radius + 5;
      
      const a1 = angle - 0.15;
      const a2 = angle + 0.15;
      
      ctx.beginPath();
      ctx.moveTo(Math.cos(a1) * innerR, Math.sin(a1) * innerR);
      ctx.lineTo(Math.cos(a1) * outerR, Math.sin(a1) * outerR);
      ctx.lineTo(Math.cos(a2) * outerR, Math.sin(a2) * outerR);
      ctx.lineTo(Math.cos(a2) * innerR, Math.sin(a2) * innerR);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }

    // Center hub
    ctx.beginPath();
    ctx.arc(0, 0, radius - 12, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Center hole
    ctx.beginPath();
    ctx.arc(0, 0, 8, 0, Math.PI * 2);
    ctx.fillStyle = '#0a0c10';
    ctx.fill();
    ctx.strokeStyle = '#00c2ff';
    ctx.stroke();

    // Teeth count label
    ctx.font = '9px monospace';
    ctx.fillStyle = '#00c2ff';
    ctx.textAlign = 'center';
    ctx.fillText(`${teeth}T`, 0, radius + 18);

    ctx.restore();
  };

  // Draw DC Motor
  const drawMotor = (ctx: CanvasRenderingContext2D, comp: Component, _time: number, isSelected: boolean) => {
    const { x, y, rotation, type } = comp;
    
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate((rotation * Math.PI) / 180);

    if (isSelected) {
      ctx.shadowColor = 'rgba(0, 238, 255, 0.6)';
      ctx.shadowBlur = 20;
    }

    ctx.strokeStyle = '#00c2ff';
    ctx.fillStyle = '#00c2ff15';
    ctx.lineWidth = 2;

    // Motor body
    ctx.beginPath();
    ctx.roundRect(-40, -25, 70, 50, 5);
    ctx.fill();
    ctx.stroke();

    // Motor shaft
    ctx.beginPath();
    ctx.moveTo(30, 0);
    ctx.lineTo(50, 0);
    ctx.stroke();

    // Connection terminals
    ctx.fillStyle = '#00ff88';
    ctx.fillRect(-42, -8, 6, 6);
    ctx.fillRect(-42, 2, 6, 6);

    // Motor type icon
    ctx.font = '10px monospace';
    ctx.fillStyle = '#00c2ff';
    ctx.textAlign = 'center';
    ctx.fillText(type === 'dc_motor' ? 'M' : type === 'stepper_motor' ? 'ST' : 'SV', -10, 5);

    ctx.restore();
  };

  // Draw gear
  const drawGear = (ctx: CanvasRenderingContext2D, comp: Component, _time: number, isSelected: boolean) => {
    const { x, y, rotation } = comp;
    const teeth = comp.teeth;
    if (typeof teeth !== 'number' || !Number.isFinite(teeth) || teeth <= 0) {
      drawUnsetMechanical(ctx, comp, 'TEETH NOT SET');
      return;
    }
    const radius = 25 + teeth * 0.4;
    
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate((rotation * Math.PI) / 180);

    if (isSelected) {
      ctx.shadowColor = 'rgba(0, 238, 255, 0.6)';
      ctx.shadowBlur = 20;
    }

    ctx.strokeStyle = '#ffa500';
    ctx.fillStyle = '#ffa50015';
    ctx.lineWidth = 2;

    // Draw gear teeth
    for (let i = 0; i < teeth; i++) {
      const angle = (i / teeth) * Math.PI * 2;
      const innerR = radius - 6;
      const outerR = radius;
      
      const a1 = angle - Math.PI / teeth * 0.8;
      const a2 = angle + Math.PI / teeth * 0.8;
      
      ctx.beginPath();
      ctx.moveTo(Math.cos(a1) * innerR, Math.sin(a1) * innerR);
      ctx.lineTo(Math.cos(a1) * outerR, Math.sin(a1) * outerR);
      ctx.lineTo(Math.cos(a2) * outerR, Math.sin(a2) * outerR);
      ctx.lineTo(Math.cos(a2) * innerR, Math.sin(a2) * innerR);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }

    // Center
    ctx.beginPath();
    ctx.arc(0, 0, radius - 10, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(0, 0, 5, 0, Math.PI * 2);
    ctx.fillStyle = '#0a0c10';
    ctx.fill();
    ctx.stroke();

    ctx.restore();
  };

  // Draw pulley
  const drawPulley = (ctx: CanvasRenderingContext2D, comp: Component, _time: number, isSelected: boolean) => {
    const { x, y, rotation } = comp;
    const diameter = comp.diameter;
    if (typeof diameter !== 'number' || !Number.isFinite(diameter) || diameter <= 0) {
      drawUnsetMechanical(ctx, comp, 'DIAMETER NOT SET');
      return;
    }
    const radius = diameter * 0.4;
    
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate((rotation * Math.PI) / 180);

    if (isSelected) {
      ctx.shadowColor = 'rgba(0, 238, 255, 0.6)';
      ctx.shadowBlur = 20;
    }

    ctx.strokeStyle = '#ff6600';
    ctx.fillStyle = '#ff660015';
    ctx.lineWidth = 2;

    // Grooved pulley
    ctx.beginPath();
    ctx.ellipse(0, 0, radius, radius * 0.6, 0, 0, Math.PI * 2);
    ctx.stroke();

    // Inner groove
    ctx.beginPath();
    ctx.ellipse(0, 0, radius - 5, (radius - 5) * 0.6, 0, 0, Math.PI * 2);
    ctx.stroke();

    // Center
    ctx.beginPath();
    ctx.arc(0, 0, 5, 0, Math.PI * 2);
    ctx.fillStyle = '#0a0c10';
    ctx.fill();
    ctx.strokeStyle = '#ff6600';
    ctx.stroke();

    ctx.restore();
  };

  const drawShaft = (ctx: CanvasRenderingContext2D, comp: Component, isSelected: boolean) => {
    const diameter = comp.diameter;
    ctx.save();
    ctx.translate(comp.x, comp.y);
    ctx.rotate((comp.rotation * Math.PI) / 180);
    if (isSelected) {
      ctx.shadowColor = 'rgba(255, 176, 32, 0.6)';
      ctx.shadowBlur = 15;
    }
    ctx.strokeStyle = '#ffa500';
    ctx.fillStyle = '#ffa500';
    ctx.lineWidth = typeof diameter === 'number' && Number.isFinite(diameter) && diameter > 0
      ? Math.max(2, Math.min(12, diameter))
      : 2;
    ctx.setLineDash(typeof diameter === 'number' && Number.isFinite(diameter) && diameter > 0 ? [] : [5, 4]);
    ctx.beginPath();
    ctx.moveTo(-45, 0);
    ctx.lineTo(45, 0);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.font = '9px monospace';
    ctx.textAlign = 'center';
    ctx.fillText(typeof diameter === 'number' && Number.isFinite(diameter) && diameter > 0
      ? `${diameter} mm` : 'DIAMETER NOT SET', 0, 25);
    ctx.restore();
  };

  // Draw chain between sprockets
  const drawChain = (ctx: CanvasRenderingContext2D, chain: ChainConnection, _time: number) => {
    const startComp = components.find(c => c.id === chain.startSprocketId);
    const endComp = components.find(c => c.id === chain.endSprocketId);
    if (!startComp || !endComp) return;

    const path = getChainPath(startComp, endComp);
    
    if (path.points.length < 2) return;

    ctx.save();
    ctx.strokeStyle = '#888888';
    ctx.lineWidth = 3;
    ctx.setLineDash([]);

    // Draw chain path
    ctx.beginPath();
    ctx.moveTo(path.points[0].x, path.points[0].y);
    for (let i = 1; i < path.points.length; i++) {
      ctx.lineTo(path.points[i].x, path.points[i].y);
    }
    ctx.stroke();

    // Static links distributed by arc length; no motion is simulated.
    const segLengths: number[] = [];
    let totalDist = 0;
    for (let i = 0; i < path.points.length - 1; i++) {
      const len = Math.hypot(
        path.points[i + 1].x - path.points[i].x,
        path.points[i + 1].y - path.points[i].y
      );
      segLengths.push(len);
      totalDist += len;
    }
    const numLinks = Math.floor(totalDist / 10);
    if (numLinks > 0 && totalDist > 0) {
      for (let i = 0; i < numLinks; i++) {
        const t = i / numLinks;
        let targetDist = t * totalDist;
        let segIdx = 0;
        while (segIdx < segLengths.length - 1 && targetDist > segLengths[segIdx]) {
          targetDist -= segLengths[segIdx];
          segIdx++;
        }
        const segLen = segLengths[segIdx];
        const segT = segLen > 0 ? targetDist / segLen : 0;
        const p0 = path.points[segIdx];
        const p1 = path.points[segIdx + 1];
        const linkX = p0.x + (p1.x - p0.x) * segT;
        const linkY = p0.y + (p1.y - p0.y) * segT;

        ctx.beginPath();
        ctx.arc(linkX, linkY, 3, 0, Math.PI * 2);
        ctx.fillStyle = i % 2 === 0 ? '#666' : '#888';
        ctx.fill();
      }
    }

    ctx.restore();
  };

  // Draw component
  const drawComponent = (ctx: CanvasRenderingContext2D, comp: Component, _time: number) => {
    const isSelected = selectedComponent === comp.id;
    const isMechanical = ['sprocket', 'gear', 'pulley', 'shaft'].includes(comp.type);
    const isMotor = ['dc_motor', 'stepper_motor', 'servo_motor'].includes(comp.type);
    const isMotorPart = ['stator', 'rotor', 'coil', 'magnet', 'bearing'].includes(comp.type);

    if (isMechanical) {
      if (comp.type === 'sprocket') {
        drawSprocket(ctx, comp, 0, isSelected);
      } else if (comp.type === 'gear') {
        drawGear(ctx, comp, 0, isSelected);
      } else if (comp.type === 'pulley') {
        drawPulley(ctx, comp, 0, isSelected);
      } else if (comp.type === 'shaft') {
        drawShaft(ctx, comp, isSelected);
      }
    } else if (isMotor) {
      drawMotor(ctx, comp, 0, isSelected);
    } else if (isMotorPart) {
      drawMotorPart(ctx, comp, 0, isSelected);
    } else {
      drawElectricalComponent(ctx, comp, 0, isSelected);
    }
  };

  const drawMotorPart = (ctx: CanvasRenderingContext2D, comp: Component, _time: number, isSelected: boolean) => {
    ctx.save();
    ctx.translate(comp.x, comp.y);
    ctx.rotate((comp.rotation * Math.PI) / 180);

    if (isSelected) {
      ctx.shadowColor = 'rgba(0, 238, 255, 0.6)';
      ctx.shadowBlur = 20;
    }

    ctx.lineWidth = 2;

    switch (comp.type) {
      case 'stator':
        ctx.strokeStyle = '#8899aa';
        ctx.fillStyle = '#8899aa15';
        ctx.beginPath();
        ctx.arc(0, 0, 60, 0, Math.PI * 2);
        ctx.arc(0, 0, 45, 0, Math.PI * 2, true);
        ctx.fill();
        ctx.stroke();
        // Slots
        for(let i=0; i<12; i++) {
          ctx.beginPath();
          const a = (i/12)*Math.PI*2;
          ctx.moveTo(Math.cos(a)*45, Math.sin(a)*45);
          ctx.lineTo(Math.cos(a)*55, Math.sin(a)*55);
          ctx.stroke();
        }
        break;
      case 'rotor':
        ctx.strokeStyle = '#aaaaaa';
        ctx.fillStyle = '#aaaaaa30';
        ctx.beginPath();
        ctx.arc(0, 0, 40, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(0, 0, 10, 0, Math.PI * 2);
        ctx.fillStyle = '#111';
        ctx.fill();
        ctx.stroke();
        break;
      case 'coil':
        ctx.strokeStyle = '#ff8800'; // Copper
        ctx.fillStyle = '#ff880020';
        ctx.beginPath();
        ctx.roundRect(-20, -10, 40, 20, 5);
        ctx.fill();
        ctx.stroke();
        // Windings
        for(let i=-15; i<=15; i+=5) {
          ctx.beginPath();
          ctx.moveTo(i, -10);
          ctx.lineTo(i, 10);
          ctx.stroke();
        }
        break;
      case 'magnet':
        ctx.strokeStyle = '#ff3333';
        ctx.fillStyle = '#ff333340';
        ctx.fillRect(-15, -10, 15, 20);
        ctx.strokeRect(-15, -10, 15, 20);
        ctx.strokeStyle = '#3333ff';
        ctx.fillStyle = '#3333ff40';
        ctx.fillRect(0, -10, 15, 20);
        ctx.strokeRect(0, -10, 15, 20);
        ctx.fillStyle = '#fff';
        ctx.font = '10px monospace';
        ctx.fillText('N', -7, 4);
        ctx.fillText('S', 8, 4);
        break;
      case 'bearing':
        ctx.strokeStyle = '#gold';
        ctx.fillStyle = '#ffff0020';
        ctx.beginPath();
        ctx.arc(0, 0, 15, 0, Math.PI * 2);
        ctx.arc(0, 0, 8, 0, Math.PI * 2, true);
        ctx.fill();
        ctx.stroke();
        // Balls
        ctx.fillStyle = '#ddd';
        for(let i=0; i<8; i++) {
          const a = (i/8)*Math.PI*2;
          ctx.beginPath();
          ctx.arc(Math.cos(a)*11.5, Math.sin(a)*11.5, 2.5, 0, Math.PI*2);
          ctx.fill();
        }
        break;
    }

    // Draw pins
    comp.pins.forEach(pin => {
      ctx.beginPath();
      ctx.arc(pin.x, pin.y, 3, 0, Math.PI * 2);
      ctx.fillStyle = pin.connected ? '#00ff88' : '#00eeff';
      ctx.fill();
    });

    // Label
    ctx.font = '8px monospace';
    ctx.fillStyle = '#00c2ff';
    ctx.textAlign = 'center';
    ctx.fillText(comp.label, 0, 25);

    ctx.restore();
  };

  // Draw electrical component (simplified)
  const drawElectricalComponent = (ctx: CanvasRenderingContext2D, comp: Component, _time: number, isSelected: boolean) => {
    ctx.save();
    ctx.translate(comp.x, comp.y);
    ctx.rotate((comp.rotation * Math.PI) / 180);

    if (isSelected) {
      ctx.shadowColor = 'rgba(0, 238, 255, 0.4)';
      ctx.shadowBlur = 15;
    }

    ctx.strokeStyle = isSelected ? '#00eeff' : '#00c2ff';
    ctx.fillStyle = '#00c2ff10';
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';

    switch (comp.type) {
      case 'resistor':
        ctx.beginPath();
        ctx.moveTo(-30, 0);
        ctx.lineTo(-20, 0);
        ctx.lineTo(-15, -10);
        ctx.lineTo(-5, 10);
        ctx.lineTo(5, -10);
        ctx.lineTo(15, 10);
        ctx.lineTo(20, 0);
        ctx.lineTo(30, 0);
        ctx.stroke();
        break;
      case 'capacitor':
        ctx.beginPath();
        ctx.moveTo(-30, 0); ctx.lineTo(-5, 0); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(-5, -15); ctx.lineTo(-5, 15); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(5, -15); ctx.lineTo(5, 15); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(5, 0); ctx.lineTo(30, 0); ctx.stroke();
        break;
      case 'vcc':
        ctx.beginPath();
        ctx.moveTo(0, 15); ctx.lineTo(0, -5); ctx.stroke();
        ctx.beginPath();
        ctx.arc(0, -10, 10, Math.PI, 0, false); ctx.stroke();
        ctx.fillStyle = '#00ff88';
        ctx.font = 'bold 10px monospace';
        ctx.textAlign = 'center';
        ctx.fillText('VCC', 0, -25);
        break;
      case 'gnd':
        ctx.beginPath();
        ctx.moveTo(0, -15); ctx.lineTo(0, 0); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(-12, 0); ctx.lineTo(12, 0); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(-8, 5); ctx.lineTo(8, 5); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(-4, 10); ctx.lineTo(4, 10); ctx.stroke();
        break;
      case 'led':
        ctx.beginPath();
        ctx.moveTo(-30, 0); ctx.lineTo(-10, 0); ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(-10, -12); ctx.lineTo(-10, 12); ctx.lineTo(10, 0); ctx.closePath();
        ctx.fillStyle = 'rgba(255, 50, 50, 0.3)';
        ctx.fill(); ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(10, -12); ctx.lineTo(10, 12); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(10, 0); ctx.lineTo(30, 0); ctx.stroke();
        break;
      default:
        ctx.beginPath();
        ctx.roundRect(-25, -15, 50, 30, 3);
        ctx.fill();
        ctx.stroke();
    }

    // Draw pins
    comp.pins.forEach(pin => {
      ctx.beginPath();
      ctx.arc(pin.x, pin.y, 3, 0, Math.PI * 2);
      ctx.fillStyle = pin.connected ? '#00ff88' : '#00eeff';
      ctx.fill();
    });

    // Label
    ctx.font = '9px monospace';
    ctx.fillStyle = '#888';
    ctx.textAlign = 'center';
    ctx.fillText(comp.label, 0, 40);

    ctx.font = '8px monospace';
    ctx.fillStyle = '#00c2ff';
    ctx.fillText(comp.value, 0, 52);

    ctx.restore();
  };

  // Canvas rendering: redraw authored state only; never animate a solver result.
  useEffect(() => {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const render = () => {
      const rect = container.getBoundingClientRect();
      const width = Math.max(1, Math.round(rect.width));
      const height = Math.max(1, Math.round(rect.height));
      if (canvas.width !== width) canvas.width = width;
      if (canvas.height !== height) canvas.height = height;
      const w = canvas.width, h = canvas.height;

      ctx.fillStyle = '#0a0c10';
      ctx.fillRect(0, 0, w, h);

      ctx.strokeStyle = 'rgba(30, 34, 48, 0.5)';
      ctx.lineWidth = 0.5;
      for (let x = 0; x < w; x += GRID_SIZE) {
        ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
      }
      for (let y = 0; y < h; y += GRID_SIZE) {
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
      }

      chainConnections.forEach(chain => drawChain(ctx, chain, 0));
      wires.forEach(wire => {
        ctx.strokeStyle = wire.selected ? '#ff3366' : '#00eeff';
        ctx.lineWidth = wire.selected ? 3 : 2;
        ctx.beginPath();
        ctx.moveTo(wire.startX, wire.startY);
        ctx.lineTo(wire.endX, wire.endY);
        ctx.stroke();
        for (const point of [{ x: wire.startX, y: wire.startY }, { x: wire.endX, y: wire.endY }]) {
          ctx.beginPath(); ctx.arc(point.x, point.y, 4, 0, Math.PI * 2);
          ctx.fillStyle = wire.selected ? '#ff3366' : '#00eeff'; ctx.fill();
        }
      });

      if (wireStart) {
        ctx.strokeStyle = 'rgba(0, 238, 255, 0.6)';
        ctx.lineWidth = 2;
        ctx.setLineDash([5, 5]);
        ctx.beginPath(); ctx.moveTo(wireStart.x, wireStart.y); ctx.lineTo(mousePos.x, mousePos.y); ctx.stroke();
        ctx.setLineDash([]);
      }
      if (chainStart) {
        const startComp = components.find(c => c.id === chainStart);
        if (startComp && ['sprocket', 'gear', 'pulley'].includes(startComp.type)) {
          ctx.strokeStyle = 'rgba(136, 136, 136, 0.6)';
          ctx.lineWidth = 3;
          ctx.setLineDash([5, 5]);
          ctx.beginPath(); ctx.moveTo(startComp.x, startComp.y); ctx.lineTo(mousePos.x, mousePos.y); ctx.stroke();
          ctx.setLineDash([]);
        }
      }

      components.forEach(comp => drawComponent(ctx, comp, 0));
      if (dragging && dragging.fromPalette) {
        ctx.globalAlpha = 0.5;
        drawComponent(ctx, createComponent(dragging.type, mousePos.x, mousePos.y), 0);
        ctx.globalAlpha = 1;
      }
    };

    render();
    const observer = new ResizeObserver(render);
    observer.observe(container);
    return () => observer.disconnect();
  }, [components, wires, chainConnections, selectedComponent, wireStart, chainStart, mousePos, dragging]);

  // Mouse handlers
  const handleMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    if (selectedTool === 'wire') {
      if (!wireStart) {
        setWireStart({ x: snapToGrid(x), y: snapToGrid(y) });
      } else {
        setWires(prev => [...prev, {
          id: generateId(), startX: wireStart.x, startY: wireStart.y,
          endX: snapToGrid(x), endY: snapToGrid(y), selected: false,
        }]);
        setWireStart(null);
      }
    } else if (selectedTool === 'chain') {
      const clickedSprocket = components.find(comp => {
        if (!['sprocket', 'gear', 'pulley', 'dc_motor', 'stepper_motor', 'servo_motor'].includes(comp.type)) return false;
        const dx = x - comp.x, dy = y - comp.y;
        return Math.sqrt(dx * dx + dy * dy) < 40;
      });

      if (clickedSprocket) {
        if (!chainStart) {
          setChainStart(clickedSprocket.id);
        } else if (chainStart !== clickedSprocket.id) {
          setChainConnections(prev => [...prev, {
            id: generateId(),
            startSprocketId: chainStart,
            endSprocketId: clickedSprocket.id,
            startAngle: 0,
            endAngle: 0,
          }]);
          setChainStart(null);
        }
      } else {
        setChainStart(null);
      }
    } else if (selectedTool === 'select') {
      const clickedComp = components.find(comp => {
        const dx = x - comp.x, dy = y - comp.y;
        return Math.sqrt(dx * dx + dy * dy) < 35;
      });

      if (clickedComp) {
        setSelectedComponent(clickedComp.id);
        setComponents(prev => prev.map(c => ({ ...c, selected: c.id === clickedComp.id })));
      } else {
        setSelectedComponent(null);
        setComponents(prev => prev.map(c => ({ ...c, selected: false })));
      }
    } else if (selectedTool === 'delete') {
      const clickedComp = components.find(comp => {
        const dx = x - comp.x, dy = y - comp.y;
        return Math.sqrt(dx * dx + dy * dy) < 35;
      });
      if (clickedComp) {
        setComponents(prev => prev.filter(c => c.id !== clickedComp.id));
        setChainConnections(prev => prev.filter(ch => 
          ch.startSprocketId !== clickedComp.id && ch.endSprocketId !== clickedComp.id
        ));
        setSelectedComponent(null);
      }
      const clickedWire = wires.find(wire => {
        const A = wire.startX, B = wire.startY, C = wire.endX, D = wire.endY;
        const dx = C - A, dy = D - B, len = Math.sqrt(dx * dx + dy * dy);
        if (len === 0) return false;
        const t = Math.max(0, Math.min(1, ((x - A) * dx + (y - B) * dy) / (len * len)));
        return Math.sqrt((x - (A + t * dx)) ** 2 + (y - (B + t * dy)) ** 2) < 10;
      });
      if (clickedWire) setWires(prev => prev.filter(w => w.id !== clickedWire.id));
      
      const clickedChain = chainConnections.find(ch => {
        const startC = components.find(c => c.id === ch.startSprocketId);
        const endC = components.find(c => c.id === ch.endSprocketId);
        if (!startC || !endC) return false;
        const dist = Math.sqrt((endC.x - startC.x) ** 2 + (endC.y - startC.y) ** 2);
        const t = ((x - startC.x) * (endC.x - startC.x) + (y - startC.y) * (endC.y - startC.y)) / (dist * dist);
        const nearX = startC.x + t * (endC.x - startC.x);
        const nearY = startC.y + t * (endC.y - startC.y);
        return Math.sqrt((x - nearX) ** 2 + (y - nearY) ** 2) < 15;
      });
      if (clickedChain) setChainConnections(prev => prev.filter(c => c.id !== clickedChain.id));
    } else if (selectedTool === 'rotate') {
      const clickedComp = components.find(comp => {
        const dx = x - comp.x, dy = y - comp.y;
        return Math.sqrt(dx * dx + dy * dy) < 35;
      });
      if (clickedComp) {
        setComponents(prev => prev.map(c =>
          c.id === clickedComp.id ? { ...c, rotation: (c.rotation + 45) % 360 } : c
        ));
      }
    }
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    setMousePos({ x: e.clientX - rect.left, y: e.clientY - rect.top });

    if (dragging && dragging.fromPalette) return;
    
    if (selectedComponent && selectedTool === 'select' && e.buttons === 1) {
      setComponents(prev => prev.map(c =>
        c.id === selectedComponent ? { ...c, x: snapToGrid(e.clientX - rect.left), y: snapToGrid(e.clientY - rect.top) } : c
      ));
    }
  };

  const handleMouseUp = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (dragging && dragging.fromPalette) {
      const canvas = canvasRef.current;
      if (canvas) {
        const rect = canvas.getBoundingClientRect();
        const newComp = createComponent(dragging.type, e.clientX - rect.left, e.clientY - rect.top);
        setComponents(prev => [...prev, newComp]);
      }
      setDragging(null);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const type = e.dataTransfer.getData('componentType') as ComponentType;
    if (type) {
      const canvas = canvasRef.current;
      if (canvas) {
        const rect = canvas.getBoundingClientRect();
        const newComp = createComponent(type, e.clientX - rect.left, e.clientY - rect.top);
        setComponents(prev => [...prev, newComp]);
      }
    }
  };

  const saveCircuit = () => {
    setCircuitErrors([]);
    const motorTypes = new Set(['dc_motor', 'stepper_motor', 'servo_motor', 'stator', 'rotor', 'coil', 'magnet', 'bearing']);
    const motorComponents = components.filter(component => motorTypes.has(component.type));
    if (motorComponents.length === 0) {
      setSaveStatus(null);
      setCircuitErrors(['Add a motor or motor component before saving a motor project.']);
      return;
    }

    const circuit: CircuitProjectRecord = {
      components: components.map(componentToRecord),
      wires: wires.map(wire => {
        const { selected: _selected, ...record } = wire;
        void _selected;
        return record;
      }),
      chains: chainConnections.map(chain => ({ ...chain })),
    };
    const authoredRpm = motorComponents.find(component => component.rpm !== undefined)?.rpm;
    try {
      saveMotorProject(motorComponents.map(componentToRecord), authoredRpm, circuit);
      // The project update triggers the restoration effect. Mark this exact
      // circuit as already restored so that effect cannot replace the save
      // confirmation with a second restoration message.
      lastCircuitRef.current = circuit;
      const rpmCount = motorComponents.filter(component => component.rpm !== undefined).length;
      setSaveStatus(`Saved ${components.length} authored ${components.length === 1 ? 'component' : 'components'}; ${rpmCount === 0 ? 'speed not recorded' : `${rpmCount} ${rpmCount === 1 ? 'component' : 'components'} with authored RPM`}. Analysis is unavailable.`);
    } catch (error) {
      setSaveStatus(null);
      setCircuitErrors([error instanceof Error ? error.message : 'The motor project could not be saved.']);
    }
  };

  const clearAll = () => {
    setComponents([]);
    setWires([]);
    setChainConnections([]);
    setSelectedComponent(null);
    setCircuitErrors([]);
  };

  const selectedCompData = components.find(c => c.id === selectedComponent);
  const filteredComponents = selectedCategory === 'electrical' ? ELECTRICAL_COMPONENTS 
    : selectedCategory === 'motors' ? MOTOR_COMPONENTS 
    : selectedCategory === 'motor_parts' ? MOTOR_PARTS
    : MECHANICAL_COMPONENTS;
  const filteredTools = TOOLS.filter(t => 
    t.category === 'all' || t.category === selectedCategory
  );

  return (
    <div className="flex h-full min-w-0 flex-col overflow-y-auto lg:flex-row lg:overflow-hidden">
      {/* Component Palette */}
      <div className="w-full flex-shrink-0 bg-forge-surface border-b lg:border-b-0 lg:border-r border-forge-border flex flex-col overflow-hidden lg:w-48">
        {/* Category Tabs */}
        <div className="flex border-b border-forge-border">
          {[
            { id: 'electrical', label: '⚡ ELEC', color: '#00eeff' },
            { id: 'motors', label: '⚙ MOTO', color: '#00ff88' },
            { id: 'motor_parts', label: '🔩 PARTS', color: '#ff3366' },
            { id: 'mechanical', label: '⚙ MECH', color: '#ffa500' },
          ].map(cat => (
            <button
              key={cat.id}
              type="button"
              aria-label={CATEGORY_LABELS[cat.id as ComponentCategory]}
              aria-pressed={selectedCategory === cat.id}
              onClick={() => setSelectedCategory(cat.id as ComponentCategory)}
              className={`flex-1 py-2 text-[7px] font-bold tracking-wider text-center transition-all ${
                selectedCategory === cat.id
                  ? 'text-white border-b-2'
                  : 'text-forge-text-muted hover:text-forge-text'
              }`}
              style={{ 
                borderBottomColor: selectedCategory === cat.id ? cat.color : 'transparent',
                backgroundColor: selectedCategory === cat.id ? `${cat.color}15` : 'transparent',
              }}
            >
              {cat.label}
            </button>
          ))}
        </div>

        <div className="flex-1 overflow-y-auto p-2 space-y-2">
          {/* Tools */}
          <div className="text-[8px] font-bold text-forge-text-muted tracking-wider mb-1 px-1">TOOLS</div>
          <div className="grid grid-cols-5 gap-1">
            {filteredTools.map(tool => (
              <button
                key={tool.id}
                type="button"
                aria-label={tool.name}
                aria-pressed={selectedTool === tool.id}
                onClick={() => setSelectedTool(tool.id)}
                className={`p-1.5 rounded text-center transition-all ${
                  selectedTool === tool.id
                    ? 'bg-forge-accent/20 text-forge-accent border border-forge-accent/40'
                    : 'bg-forge-panel/50 text-forge-text-dim hover:text-forge-text border border-transparent'
                }`}
                title={`${tool.name} (${tool.shortcut})`}
              >
                <div className="text-sm">{tool.icon}</div>
              </button>
            ))}
          </div>

          {/* Components */}
          <div className="text-[8px] font-bold text-forge-text-muted tracking-wider mb-1 px-1 mt-3">
            {selectedCategory.toUpperCase()} COMPONENTS
          </div>
          <div className="grid grid-cols-2 gap-1">
            {filteredComponents.map(comp => (
              <button
                key={comp.type}
                type="button"
                draggable
                aria-label={`Add ${comp.name}`}
                title={`Drag or click to add ${comp.name}`}
                onClick={() => setComponents(prev => [...prev, createComponent(comp.type, 200, 150)])}
                onDragStart={(e) => {
                  e.dataTransfer.setData('componentType', comp.type);
                  setDragging({ type: comp.type, fromPalette: true });
                }}
                onDragEnd={() => setDragging(null)}
                className="glass-panel rounded p-2 cursor-grab hover:border-forge-electrical/50 transition-all text-center"
              >
                <div className="text-lg mb-0.5">{comp.icon}</div>
                <div className="text-[7px] text-forge-text-dim truncate">{comp.name}</div>
              </button>
            ))}
          </div>

          {/* Authoring and persistence controls */}
          <div className="mt-4 space-y-1">
            <button
              type="button"
              onClick={saveCircuit}
              className="w-full px-3 py-2 rounded text-[9px] font-bold tracking-wider bg-forge-green/20 text-forge-green border border-forge-green/30 hover:bg-forge-green/30"
            >
              SAVE MOTOR PROJECT
            </button>
            <p className="text-[8px] leading-relaxed text-forge-text-muted">
              Circuit simulation is unavailable offline. Saving preserves authored values only; it does not calculate RPM or structural safety.
            </p>
            {saveStatus && <p role="status" className="text-[8px] leading-relaxed text-forge-green">{saveStatus}</p>}
            <button
              onClick={clearAll}
              className="w-full px-3 py-1.5 rounded text-[9px] font-semibold bg-forge-panel/50 text-forge-text-dim border border-transparent hover:text-forge-danger hover:border-forge-danger/30 transition-all"
            >
              🗑 CLEAR
            </button>
          </div>

        </div>
      </div>

      {/* Canvas Area */}
      <div ref={containerRef} className="flex min-h-[320px] w-full min-w-0 flex-1 flex-col lg:min-h-0">
        <canvas
          ref={canvasRef}
          tabIndex={0}
          aria-label="Circuit canvas"
          className="block h-full w-full min-w-0 flex-1 cursor-crosshair"
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onDrop={handleDrop}
          onDragOver={(e) => e.preventDefault()}
        />

        {/* Status Bar */}
        <div className="h-10 bg-forge-surface border-t border-forge-border flex items-center px-3 gap-4">
          <div className="flex items-center gap-2 text-[9px] text-forge-text-dim">
            <span className="font-semibold">COMPONENTS:</span>
            <span className="text-forge-electrical">{components.length}</span>
          </div>
          <div className="w-px h-4 bg-forge-border" />
          <div className="flex items-center gap-2 text-[9px] text-forge-text-dim">
            <span className="font-semibold">CHAINS:</span>
            <span className="text-forge-text-muted">{chainConnections.length}</span>
          </div>
          <div className="w-px h-4 bg-forge-border" />
          <div className="flex items-center gap-2 text-[9px] text-forge-text-dim">
            <span className="font-semibold">MOTORS:</span>
            <span className="text-forge-green">{components.filter(c => ['dc_motor', 'stepper_motor', 'servo_motor'].includes(c.type)).length}</span>
          </div>
          {circuitErrors.map((err, i) => (
            <span key={i} role="alert" className="text-[9px] text-forge-warning">⚠ {err}</span>
          ))}
          <div className="flex-1" />
          <div className="text-[8px] text-forge-text-muted">
            {selectedTool === 'chain' ? 'Click sprockets to connect with chain' : 
             selectedTool === 'wire' ? 'Click to draw wire connections' :
             'Drag components • Chain tool links sprockets'}
          </div>
        </div>
      </div>

      {/* Properties Panel */}
      <div className="w-full flex-shrink-0 bg-forge-surface border-t lg:border-t-0 lg:border-l border-forge-border p-3 overflow-y-auto lg:w-56">
        <div className="text-[9px] font-bold text-forge-electrical tracking-wider mb-3">PROPERTIES</div>

        {selectedCompData ? (
          <div className="space-y-3">
            <div className="glass-panel rounded-lg p-3">
              <div className="flex items-center justify-between mb-3">
                <span className="text-[10px] font-bold text-forge-text">{selectedCompData.type.toUpperCase()}</span>
                <span className="text-[8px] text-forge-text-muted">{selectedCompData.type}</span>
              </div>

              <div className="space-y-2 text-[9px]">
                <div>
                  <label className="text-[8px] text-forge-text-muted block mb-1">LABEL</label>
                  <input
                    type="text"
                    aria-label="Label"
                    value={selectedCompData.label}
                    onChange={(e) => setComponents(prev => prev.map(c => 
                      c.id === selectedCompData.id ? { ...c, label: e.target.value } : c
                    ))}
                    className="w-full bg-forge-panel/50 border border-forge-border rounded px-2 py-1 text-[10px] text-forge-text focus:border-forge-electrical outline-none"
                  />
                </div>

                <div>
                  <label className="text-[8px] text-forge-text-muted block mb-1">VALUE</label>
                  <input
                    type="text"
                    aria-label="Value"
                    value={selectedCompData.value}
                    onChange={(e) => setComponents(prev => prev.map(c => 
                      c.id === selectedCompData.id ? { ...c, value: e.target.value } : c
                    ))}
                    className="w-full bg-forge-panel/50 border border-forge-border rounded px-2 py-1 text-[10px] text-forge-electrical font-mono focus:border-forge-electrical outline-none"
                  />
                </div>

                {/* Motor-specific properties */}
                {['dc_motor', 'stepper_motor', 'servo_motor'].includes(selectedCompData.type) && (
                  <>
                    <div>
                      <label className="text-[8px] text-forge-text-muted block mb-1">RPM</label>
                      <input
                        type="number"
                        aria-label="RPM"
                        min={0}
                        value={selectedCompData.rpm ?? ''}
                        onChange={(e) => setComponents(prev => prev.map(c => 
                          c.id === selectedCompData.id ? { ...c, rpm: e.target.value === '' ? undefined : Number(e.target.value) } : c
                        ))}
                        className="w-full bg-forge-panel/50 border border-forge-border rounded px-2 py-1 text-[10px] text-forge-green font-mono focus:border-forge-electrical outline-none"
                      />
                    </div>
                    <div>
                      <label className="text-[8px] text-forge-text-muted block mb-1">TORQUE (Nm)</label>
                      <input
                        type="number"
                        aria-label="Torque (Nm)"
                        step="0.1"
                        value={selectedCompData.torque ?? ''}
                        onChange={(e) => setComponents(prev => prev.map(c => 
                          c.id === selectedCompData.id ? { ...c, torque: e.target.value === '' ? undefined : e.target.valueAsNumber } : c
                        ))}
                        className="w-full bg-forge-panel/50 border border-forge-border rounded px-2 py-1 text-[10px] text-forge-green font-mono focus:border-forge-electrical outline-none"
                      />
                    </div>
                    <div>
                      <label className="text-[8px] text-forge-text-muted block mb-1">DIRECTION</label>
                      <div className="flex gap-1">
                        {['cw', 'ccw'].map(dir => (
                          <button
                            key={dir}
                            type="button"
                            aria-label={dir === 'cw' ? 'Clockwise' : 'Counterclockwise'}
                            aria-pressed={selectedCompData.direction === dir}
                            onClick={() => setComponents(prev => prev.map(c => 
                              c.id === selectedCompData.id ? { ...c, direction: dir as 'cw' | 'ccw' } : c
                            ))}
                            className={`flex-1 py-1 rounded text-[8px] font-semibold transition-all ${
                              selectedCompData.direction === dir
                                ? 'bg-forge-green/30 text-forge-green border border-forge-green/50'
                                : 'bg-forge-panel/50 text-forge-text-dim border border-transparent'
                            }`}
                          >
                            {dir === 'cw' ? '↻ CW' : '↺ CCW'}
                          </button>
                        ))}
                      </div>
                    </div>
                  </>
                )}

                {/* Motor Part Properties */}
                {['stator', 'rotor', 'coil', 'magnet', 'bearing'].includes(selectedCompData.type) && (
                  <>
                    {['stator', 'rotor', 'coil', 'magnet'].includes(selectedCompData.type) && (
                      <div>
                        <label className="text-[8px] text-forge-text-muted block mb-1">MATERIAL (authored)</label>
                        <input
                        type="text"
                        aria-label="Material"
                        value={selectedCompData.material ?? ''}
                        onChange={(e) => setComponents(prev => prev.map(c =>
                          c.id === selectedCompData.id ? { ...c, material: e.target.value || undefined } : c
                        ))}
                        placeholder="Enter material"
                        list={`material-options-${selectedCompData.id}`}
                        className="w-full bg-forge-panel/50 border border-forge-border rounded px-2 py-1 text-[10px] text-forge-electrical font-mono focus:border-forge-electrical outline-none"
                      />
                      <datalist id={`material-options-${selectedCompData.id}`}>
                        {Array.from(new Set([...MATERIAL_SUGGESTIONS, ...customMaterials.map(mat => mat.name)]))
                          .map(material => <option key={material} value={material} />)}
                      </datalist>
                      </div>
                    )}
                    {selectedCompData.type === 'coil' && (
                      <div>
                        <label className="text-[8px] text-forge-text-muted block mb-1">TURNS</label>
                        <input
                          type="number"
                          aria-label="Turns"
                          min={0}
                          value={selectedCompData.turns ?? ''}
                          onChange={(e) => setComponents(prev => prev.map(c => 
                            c.id === selectedCompData.id ? { ...c, turns: e.target.value === '' ? undefined : e.target.valueAsNumber } : c
                          ))}
                          className="w-full bg-forge-panel/50 border border-forge-border rounded px-2 py-1 text-[10px] text-forge-electrical font-mono focus:border-forge-electrical outline-none"
                        />
                      </div>
                    )}
                    {selectedCompData.type === 'magnet' && (
                      <div>
                        <label className="text-[8px] text-forge-text-muted block mb-1">STRENGTH (T)</label>
                        <input
                          type="number"
                          aria-label="Magnetic strength (T)"
                          step="0.1"
                          value={selectedCompData.magneticStrength ?? ''}
                          onChange={(e) => setComponents(prev => prev.map(c => 
                            c.id === selectedCompData.id ? { ...c, magneticStrength: e.target.value === '' ? undefined : e.target.valueAsNumber } : c
                          ))}
                          className="w-full bg-forge-panel/50 border border-forge-border rounded px-2 py-1 text-[10px] text-forge-electrical font-mono focus:border-forge-electrical outline-none"
                        />
                      </div>
                    )}
                    {selectedCompData.type === 'bearing' && (
                      <div>
                        <label className="text-[8px] text-forge-text-muted block mb-1">LUBRICANT (authored)</label>
                        <input
                        type="text"
                        aria-label="Lubricant"
                        value={selectedCompData.lubricant ?? ''}
                        onChange={(e) => setComponents(prev => prev.map(c =>
                          c.id === selectedCompData.id ? { ...c, lubricant: e.target.value || undefined } : c
                        ))}
                        placeholder="Enter lubricant"
                        list={`lubricant-options-${selectedCompData.id}`}
                        className="w-full bg-forge-panel/50 border border-forge-border rounded px-2 py-1 text-[10px] text-forge-electrical font-mono focus:border-forge-electrical outline-none"
                      />
                      <datalist id={`lubricant-options-${selectedCompData.id}`}>
                        {LUBRICANT_SUGGESTIONS.map(lubricant => <option key={lubricant} value={lubricant} />)}
                      </datalist>
                      </div>
                    )}
                  </>
                )}

                {/* Mechanical dimension properties */}
                {['sprocket', 'gear', 'pulley', 'shaft'].includes(selectedCompData.type) && (
                  <>
                    <div>
                      <label className="text-[8px] text-forge-text-muted block mb-1">
                        {selectedCompData.type === 'pulley' || selectedCompData.type === 'shaft' ? 'DIAMETER (mm)' : 'TEETH'}
                      </label>
                      <input
                        type="number"
                        aria-label={selectedCompData.type === 'pulley' || selectedCompData.type === 'shaft' ? 'Diameter (mm)' : 'Teeth'}
                        min={0}
                        value={selectedCompData.type === 'pulley' || selectedCompData.type === 'shaft'
                          ? (selectedCompData.diameter ?? '') : (selectedCompData.teeth ?? '')}
                        onChange={(e) => setComponents(prev => prev.map(c => 
                          c.id === selectedCompData.id 
                            ? selectedCompData.type === 'pulley' || selectedCompData.type === 'shaft'
                              ? { ...c, diameter: e.target.value === '' ? undefined : e.target.valueAsNumber }
                              : { ...c, teeth: e.target.value === '' ? undefined : e.target.valueAsNumber }
                            : c
                        ))}
                        className="w-full bg-forge-panel/50 border border-forge-border rounded px-2 py-1 text-[10px] text-forge-electrical font-mono focus:border-forge-electrical outline-none"
                      />
                    </div>
                  </>
                )}

                {/* Rotation */}
                <div>
                  <label className="text-[8px] text-forge-text-muted block mb-1">ROTATION</label>
                  <div className="flex gap-1">
                    {[0, 45, 90, 135, 180, 225, 270, 315].map(rot => (
                      <button
                        key={rot}
                        type="button"
                        aria-label={`${rot} degrees`}
                        aria-pressed={selectedCompData.rotation === rot}
                        onClick={() => setComponents(prev => prev.map(c => 
                          c.id === selectedCompData.id ? { ...c, rotation: rot } : c
                        ))}
                        className={`flex-1 py-1 rounded text-[7px] font-semibold transition-all ${
                          selectedCompData.rotation === rot
                            ? 'bg-forge-accent/30 text-forge-accent border border-forge-accent/50'
                            : 'bg-forge-panel/50 text-forge-text-dim border border-transparent'
                        }`}
                      >
                        {rot}°
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            {/* Chain connections info */}
            {['sprocket', 'gear', 'pulley'].includes(selectedCompData.type) && (
              <div className="glass-panel rounded-lg p-3">
                <div className="text-[8px] font-bold text-forge-text-muted mb-2">CHAIN CONNECTIONS</div>
                {chainConnections.filter(ch => 
                  ch.startSprocketId === selectedCompData.id || ch.endSprocketId === selectedCompData.id
                ).length > 0 ? (
                  <div className="space-y-1">
                    {chainConnections.filter(ch => 
                      ch.startSprocketId === selectedCompData.id || ch.endSprocketId === selectedCompData.id
                    ).map(ch => {
                      const otherId = ch.startSprocketId === selectedCompData.id ? ch.endSprocketId : ch.startSprocketId;
                      const other = components.find(c => c.id === otherId);
                      return (
                        <div key={ch.id} className="flex items-center justify-between text-[8px] text-forge-text-dim">
                          <span>→ {other?.label || 'Unknown'}</span>
                          <button
                            onClick={() => setChainConnections(prev => prev.filter(c => c.id !== ch.id))}
                            className="text-forge-danger hover:text-forge-danger/70"
                          >
                            ✕
                          </button>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="text-[8px] text-forge-text-muted">Use Chain tool to connect</div>
                )}
              </div>
            )}

            <button
              onClick={() => {
                setComponents(prev => prev.filter(c => c.id !== selectedCompData.id));
                setChainConnections(prev => prev.filter(ch => 
                  ch.startSprocketId !== selectedCompData.id && ch.endSprocketId !== selectedCompData.id
                ));
                setSelectedComponent(null);
              }}
              className="w-full py-2 rounded bg-forge-danger/20 text-forge-danger text-[9px] font-bold hover:bg-forge-danger/30 transition-all"
            >
              ✕ DELETE COMPONENT
            </button>
          </div>
        ) : (
          <div className="text-center py-8">
            <div className="text-3xl mb-2 opacity-30">⚙</div>
            <div className="text-[9px] text-forge-text-muted">Select a component to edit</div>
          </div>
        )}

        {/* Mechanical Assembly Info */}
        <div className="mt-4 glass-panel rounded-lg p-3">
          <div className="text-[8px] font-bold text-forge-text-muted mb-2">MECHANICAL ASSEMBLY</div>
          <div className="space-y-2 text-[9px]">
            <div className="flex justify-between">
              <span className="text-forge-text-dim">Sprockets</span>
              <span className="text-forge-electrical font-mono">
                {components.filter(c => c.type === 'sprocket').length}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-forge-text-dim">Gears</span>
              <span className="text-forge-electrical font-mono">
                {components.filter(c => c.type === 'gear').length}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-forge-text-dim">Pulleys</span>
              <span className="text-forge-electrical font-mono">
                {components.filter(c => c.type === 'pulley').length}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-forge-text-dim">Motors with authored RPM</span>
              <span className="text-forge-green font-mono">
                {components.filter(component => component.rpm !== undefined && component.rpm > 0).length}
              </span>
            </div>
          </div>
        </div>

        {/* Quick Reference */}
        <div className="mt-4 glass-panel rounded-lg p-3">
          <div className="text-[8px] font-bold text-forge-text-muted mb-2">QUICK REFERENCE</div>
          <div className="space-y-1 text-[7px] text-forge-text-dim">
            <div>• Drag motors/sprockets from palette</div>
            <div>• Chain tool (C) links sprockets</div>
            <div>• Wire tool (W) for electrical</div>
            <div>• Save records authored components and connections</div>
            <div>• Simulation and gear-ratio analysis are unavailable</div>
          </div>
        </div>
      </div>
    </div>
  );
}
