// Headless verification of the Viewport3D Rapier drop logic (no WebGL needed).
import { presetTable } from '../src/workshop/structuralAssembly';
import { solveStructural } from '../src/offline/structuralSolver';

async function main() {
  const RAPIER = (await import('@dimforge/rapier3d-compat')).default;
  await RAPIER.init();

  const members = presetTable('MAT-STEEL-STRUCT');
  const solved = solveStructural(members, 'MAT-STEEL-STRUCT', 250);
  console.log('solver:', solved.ok, solved.parts.length, 'parts, peak ratio',
    Math.max(...solved.parts.map(p => p.stressRatio)).toFixed(2));

  const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  world.timestep = 1 / 60;
  const ground = world.createRigidBody(RAPIER.RigidBodyDesc.fixed().setTranslation(0, -0.05, 0));
  world.createCollider(RAPIER.ColliderDesc.cuboid(20, 0.05, 20).setFriction(0.9), ground);

  const entries: any[] = [];
  for (const m of members) {
    const y0 = m.kind === 'rod' ? m.cy : m.cy + m.length / 2;
    const lift = 0.35 + Math.random() * 0.45;
    const body = world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic().setTranslation(m.cx, y0 + lift, m.cz)
    );
    const cd = m.kind === 'rod'
      ? RAPIER.ColliderDesc.roundCylinder(m.length / 2, m.width / 2)
      : RAPIER.ColliderDesc.cuboid(m.width / 2, m.length / 2, m.height / 2);
    cd.setDensity(7850).setRestitution(0.12).setFriction(0.85);
    world.createCollider(cd, body);
    const mass = Math.max(body.mass(), 0.5);
    body.applyImpulse({ x: (Math.random() - 0.5) * mass * 1.4, y: 0, z: (Math.random() - 0.5) * mass * 1.4 }, true);
    body.setAngvel({ x: (Math.random() - 0.5) * 3, y: (Math.random() - 0.5) * 3, z: (Math.random() - 0.5) * 3 }, true);
    entries.push({ body, name: m.name, y0 });
  }

  for (let i = 0; i < 600; i++) world.step(); // 10 simulated seconds

  let settled = 0;
  for (const e of entries) {
    const t = e.body.translation();
    const rest = e.body.isSleeping() || Math.abs(e.body.linvel().y) < 0.05;
    if (rest && t.y > -0.2) settled++;
    console.log(`${e.name.padEnd(10)} y0=${e.y0.toFixed(2)} -> y=${t.y.toFixed(3)} ${rest ? '(resting)' : '(still moving)'}`);
  }
  console.log(settled === entries.length ? 'PASS: all bodies settled on ground' : `PARTIAL: ${settled}/${entries.length} settled`);
}
main().catch(e => { console.error('FAIL', e); process.exit(1); });
