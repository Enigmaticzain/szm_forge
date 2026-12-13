/**
 * profileLoops.ts — order-agnostic loop assembly for 2D sketch polylines.
 *
 * The existing extrusion fast path requires line entities in exact draw order.
 * Real sketches aren't like that (DXF imports, multi-stroke drawing, undo).
 * This module assembles closed loops from an UNORDERED segment soup with
 * endpoint tolerance snapping, so extrusion/revolve "just work".
 *
 * Honest behaviour:
 *   - Gaps larger than `tolerance` leave an OPEN CHAIN, counted and reported —
 *     never silently bridged.
 *   - Multi-loop sketches keep every loop; callers typically take the largest
 *     while reporting the others were left out.
 *   - Dangling spurs (degree-1 stubs inside a component) trim out as open
 *     chains rather than corrupting the loop.
 */

export interface Segment2 {
  p1: [number, number];
  p2: [number, number];
}

export interface LoopAssemblyResult {
  /** Ordered point loops (repeat-free — the closure edge is implicit). */
  loops: [number, number][][];
  /** How many open polylines remain (not part of any loop). */
  openChains: number;
  /** Connected components found with no closed loop at all. */
  unclosedComponents: number;
}

export function assembleLoops(segments: Segment2[], tolerance = 0.05): LoopAssemblyResult {
  if (segments.length === 0) return { loops: [], openChains: 0, unclosedComponents: 0 };

  // Node snapping: canonical-key map, first point wins per tolerance cell.
  const nodeOf = new Map<string, number>();
  const points: [number, number][] = [];
  const key = (x: number, y: number) => `${Math.round(x / tolerance)}:${Math.round(y / tolerance)}`;
  const getNode = (p: [number, number]) => {
    const k = key(p[0], p[1]);
    let n = nodeOf.get(k);
    if (n === undefined) {
      n = points.length;
      points.push(p);
      nodeOf.set(k, n);
    }
    return n;
  };

  // Build undirected adjacency with per-edge segment index.
  const adj = new Map<number, { to: number; seg: number }[]>();
  let lastSeg = 0;
  for (const s of segments) {
    const a = getNode(s.p1);
    const b = getNode(s.p2);
    if (a === b) continue; // zero-length degenerate
    (adj.get(a) ?? adj.set(a, []).get(a)!).push({ to: b, seg: lastSeg });
    (adj.get(b) ?? adj.set(b, []).get(b)!).push({ to: a, seg: lastSeg });
    lastSeg++;
  }

  const visitedSeg = new Set<number>();
  const visitedNodeGlobal = new Set<number>();
  const loops: [number, number][][] = [];
  let openChains = 0;
  let unclosedComponents = 0;

  const nodes = [...adj.keys()];
  for (const start of nodes) {
    if (visitedNodeGlobal.has(start)) continue;
    // collect component (BFS)
    const stack = [start];
    const comp: number[] = [];
    const compMarked = new Set<number>();
    while (stack.length) {
      const n = stack.pop()!;
      if (compMarked.has(n)) continue;
      compMarked.add(n);
      comp.push(n);
      for (const e of adj.get(n) ?? []) if (!compMarked.has(e.to)) stack.push(e.to);
    }
    comp.forEach(n => visitedNodeGlobal.add(n));

    // closed-loop extraction via repeated left-turn-free walking: simplest
    // robust approach for planar sketch graphs where loops are simple cycles —
    // walk edges; when we return to the walk start we found a loop.
    const compSet = new Set(comp);
    const edgesUsed = new Set<number>();

    const walkFrom = (s: number, firstEdge: { to: number; seg: number }): [number, number][] | null => {
      // walk: start → first edge → keep going; at junctions prefer the FIRST
      // unused edge (graph is small; backtracking not needed for simple loops)
      const path: number[] = [s];
      const localUsed = new Set<number>([firstEdge.seg]);
      let cur = firstEdge.to;
      let guard = 0;
      while (guard++ < 10000) {
        path.push(cur);
        if (cur === s) {
          // closed. strip if path looks like A→B→A (spike)
          if (path.length >= 4) {
            localUsed.forEach(seg => edgesUsed.add(seg));
            return path.map(n => points[n]);
          }
          return null;
        }
        const next = (adj.get(cur) ?? []).find(e => !localUsed.has(e.seg) && compSet.has(e.to));
        if (!next) {
          // dead end — reopen: if we can still walk back to s via visited edges it's a spike
          return null;
        }
        localUsed.add(next.seg);
        cur = next.to;
      }
      return null;
    };

    let foundLoopHere = false;
    for (const n of comp) {
      for (const e of adj.get(n) ?? []) {
        if (edgesUsed.has(e.seg) || visitedSeg.has(e.seg)) continue;
        const loop = walkFrom(n, e);
        if (loop) {
          foundLoopHere = true;
          visitedSeg.add(e.seg);
          // drop the duplicated start point (walkFrom returns a closed ring)
          const ring = loop.slice(0, -1);
          if (ring.length >= 3) loops.push(ring);
          break; // restart scan for remaining edges in this component
        }
        // probe returned dead end — do not mark the edge: another probe may
        // close through it; leftovers fall out as open-chain accounting below.
      }
    }

    // any component edges not in loops → open chain accounting
    const compSegments = new Set<number>();
    for (const n of comp) for (const e of adj.get(n) ?? []) compSegments.add(e.seg);
    const unused = [...compSegments].filter(seg => !visitedSeg.has(seg) && !edgesUsed.has(seg));
    if (unused.length > 0) {
      openChains++;
      if (!foundLoopHere) unclosedComponents++;
    }
  }

  // Largest first — stable, deterministic for callers that take loops[0].
  loops.sort((a, b) => Math.abs(signedArea(b)) - Math.abs(signedArea(a)));
  return { loops, openChains, unclosedComponents };
}

function signedArea(loop: [number, number][]): number {
  let a = 0;
  for (let i = 0; i < loop.length; i++) {
    const [x1, y1] = loop[i];
    const [x2, y2] = loop[(i + 1) % loop.length];
    a += x1 * y2 - x2 * y1;
  }
  return a / 2;
}

type Point = Segment2['p1'];
const distance = (a: Point, b: Point) => Math.hypot(a[0] - b[0], a[1] - b[1]);

function joinCorner(a: Point, farA: Point, b: Point, farB: Point, limit: number): Point {
  if (a[0] === b[0] && a[1] === b[1]) return a;
  const ax = farA[0] - a[0], ay = farA[1] - a[1];
  const bx = farB[0] - b[0], by = farB[1] - b[1];
  const det = ax * by - ay * bx;
  if (Math.abs(det) > 1e-12 * Math.hypot(ax, ay) * Math.hypot(bx, by)) {
    const t = ((b[0] - a[0]) * by - (b[1] - a[1]) * bx) / det;
    const corner: Point = [a[0] + t * ax, a[1] + t * ay];
    if (Math.max(distance(corner, a), distance(corner, b)) <= limit) return corner;
  }
  return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
}

function isSimple(loop: Point[]): boolean {
  const turn = (a: Point, b: Point, c: Point) =>
    Math.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
  const edges = loop.map((a, i) => {
    const b = loop[(i + 1) % loop.length];
    return { a, b, i, left: Math.min(a[0], b[0]), right: Math.max(a[0], b[0]),
      bottom: Math.min(a[1], b[1]), top: Math.max(a[1], b[1]) };
  }).sort((a, b) => a.left - b.left);
  for (let i = 0; i < edges.length; i++) {
    const e = edges[i];
    for (let j = i + 1; j < edges.length && edges[j].left <= e.right; j++) {
      const f = edges[j];
      if (f.bottom > e.top || f.top < e.bottom) continue;
      const separation = Math.abs(e.i - f.i);
      if (separation === 1 || separation === loop.length - 1) continue;
      if (turn(e.a, e.b, f.a) * turn(e.a, e.b, f.b) <= 0 &&
          turn(f.a, f.b, e.a) * turn(f.a, f.b, e.b) <= 0) return false;
    }
  }
  return true;
}

/** Extrusion requires all segments to form one simple polygon. Unlike the
 * import preview it cannot keep just the largest loop. Mirrors _line_loop_mm. */
export function singleProfileLoop(segments: Segment2[], toleranceMm: number): Point[] | null {
  if (segments.length < 3) return null;
  const limit = toleranceMm + 1e-12;
  const points = segments.flatMap(s => [s.p1, s.p2]);
  const buckets = new Map<string, number[]>();
  const partner = new Int32Array(points.length).fill(-1);
  for (const [i, p] of points.entries()) {
    const x = Math.floor(p[0] / (2 * limit)), y = Math.floor(p[1] / (2 * limit));
    for (const dx of [-1, 0, 1]) {
      for (const dy of [-1, 0, 1]) {
        for (const j of buckets.get(`${x + dx}:${y + dy}`) ?? []) {
          if (distance(p, points[j]) > limit) continue;
          if ((i ^ 1) === j || partner[i] !== -1 || partner[j] !== -1) return null;
          partner[i] = j;
          partner[j] = i;
        }
      }
    }
    const key = `${x}:${y}`;
    const bucket = buckets.get(key) ?? [];
    bucket.push(i);
    buckets.set(key, bucket);
  }
  if (partner.includes(-1)) return null;

  const loop: Point[] = [];
  let i = 0;
  do {
    const j = partner[i];
    const [a, b] = points[i][0] < points[j][0] ||
      (points[i][0] === points[j][0] && points[i][1] <= points[j][1]) ? [i, j] : [j, i];
    loop.push(joinCorner(points[a], points[a ^ 1], points[b], points[b ^ 1], limit));
    i = j ^ 1; // Walk along the paired segment to its other endpoint.
  } while (i !== 0);
  return loop.length === segments.length && isSimple(loop) ? loop : null;
}
