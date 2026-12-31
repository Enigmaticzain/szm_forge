"""Candidate operations for the annual briefs. No optional imports until a local trial runs."""
import csv
from functools import lru_cache
from importlib import import_module, metadata
from io import BytesIO
import math
from pathlib import Path
import platform
import sys
import tempfile

MAP = Path(__file__).resolve().parents[1] / 'docs/engineering/annual/technology.csv'


def sql(db, action):
    source = db.connect(':memory:')
    dest = db.connect(':memory:')
    try:
        if action == 'index':
            source.execute('create virtual table docs using fts5(body)')
            source.execute("insert into docs values ('M8 steel bolt')")
            return source.execute("select count(*) from docs where docs match 'bolt'").fetchone()[0]
        source.execute('create table revision(n integer primary key)')
        source.execute('insert into revision values (1)')
        source.commit()
        if action == 'backup':
            source.backup(dest)
            return dest.execute('select n from revision').fetchone()[0]
        source.execute('update revision set n=2')
        source.rollback()
        return source.execute('select n from revision').fetchone()[0]
    finally:
        source.close()
        dest.close()


def exchange(cq):
    with tempfile.TemporaryDirectory() as tmp:
        path = str(Path(tmp)/'cube.step')
        cq.exporters.export(cq.Workplane().box(10,10,10), path)
        return cq.importers.importStep(path).val().Volume()


def dxf(lib):
    doc = lib.new()
    line = doc.modelspace().add_line((0, 0), (3, 4))
    return line.dxf.start.distance(line.dxf.end)


def members(lib):
    buf = BytesIO()
    with lib.ZipFile(buf,'w') as out:
        out.writestr('part.json', '{}')
    with lib.ZipFile(buf) as reopened:
        return len(reopened.infolist())


def topo(lib):
    return list(lib.TopologicalSorter({'result':{'mesh'},'mesh':{'solid'}}).static_order()).index('result')


def fifo(lib):
    q = []
    for t in (3,1,2):
        lib.heappush(q,t)
    return lib.heappop(q)


def cached(lib):
    f = lib.lru_cache(1)(abs)
    f(-2)
    f(-2)
    return f.cache_info().hits


def change_tracker(lib):
    c = lib.Counter(['a','a','b'])
    c.subtract(['a','b'])
    return c['a']


def latency(lib):
    start = lib.perf_counter_ns()
    return int(lib.perf_counter_ns() >= start)


def probe_gain(lib):
    model = lib.GaussianProcessRegressor(alpha=1e-10, optimizer=None)
    return model.fit([[0.],[1.]], [0.,2.]).predict([[1.]])[0]


def trigger(lib):
    def limit(t, y):
        return y[0] - 2
    return lib.solve_ivp(lambda t,y: [1.], (0,3), [0.], events=limit).t_events[0][0]


def voxel(cq):
    return cq.Workplane().box(4,4,4)


# Operation -> (module, API, intended scope, executable control, independent expected value).
# Keys are resolved here only. Neither CSV contents nor a return selects arbitrary imports.
TOOLS = {
    'dag': ('graphlib','TopologicalSorter','order dependent work and expose cycles',topo,2),
    'key': ('uuid','uuid5','derive repeatable scoped identifiers',lambda m: m.uuid5(m.NAMESPACE_URL,'forge/part/1').version,5),
    'diff': ('difflib','SequenceMatcher','isolate changed record ranges',lambda m: len(m.SequenceMatcher(None,'abc','adc').get_opcodes()),3),
    'merge': ('collections','ChainMap','resolve layered values before checking conflicts',lambda m: m.ChainMap({'v':2},{'v':1})['v'],2),
    'db': ('sqlite3','Connection.rollback','roll back an interrupted change',lambda m:sql(m,'db'),1),
    'backup': ('sqlite3','Connection.backup','copy a consistent state for recovery tests',lambda m:sql(m,'backup'),1),
    'index': ('sqlite3','FTS5','retrieve records with a scoped text query',lambda m:sql(m,'index'),1),
    'schema': ('pydantic','TypeAdapter.validate_python','validate typed fields at the boundary',lambda m:m.TypeAdapter(list[int]).validate_python([2,3],strict=True)[1],3),
    'hash': ('hashlib','sha256','bind evidence to exact bytes',lambda m:int(m.sha256(b'abc').hexdigest().startswith('ba7816bf')),1),
    'trace': ('json','dumps','serialize sorted evidence fields with stable separators',lambda m:len(m.dumps({'b':2,'a':1},sort_keys=True,separators=(',',':'))),13),
    'cancel': ('concurrent.futures','Future.cancel','cancel queued work before execution',lambda m:int(m.Future().cancel()),1),
    'cache': ('functools','lru_cache','bound retained results keyed by revision',cached,1),
    'policy': ('enum','Flag','represent explicit grants and intersect allowed operations',lambda m:m.Flag('Grant','READ WRITE')(3).value,3),
    'archive': ('zipfile','ZipFile.infolist','inventory members without extracting files',members,1),
    'redact': ('re','sub','mask known fields in synthetic logs before further review',lambda m:len(m.sub(r'id=\d+','id=*','id=123')),4),
    'packages': ('importlib.metadata','distributions','enumerate installed distributions and versions',lambda m:int(any(d.version for d in m.distributions())),1),
    'paths': ('pathlib','PurePosixPath.parts','inspect path segments before any filesystem operation',lambda m:len(m.PurePosixPath('a/b/c').parts),3),
    'parse': ('re','fullmatch','extract fields from a bounded designation grammar',lambda m:int(m.fullmatch(r'M(\d+)','M8')[1]),8),
    'fraction': ('fractions','Fraction','preserve fractional dimensions exactly',lambda m:float(m.Fraction('3/8')),.375),
    'date': ('datetime','datetime.fromisoformat','normalize timestamps and compare validity windows',lambda m:m.datetime.fromisoformat('2027-01-01T00:00:00Z').year,2027),
    'events': ('heapq','heappush / heappop','order events by time and stable tie breaker',fifo,1),
    'clock': ('time','perf_counter_ns','measure elapsed time on a monotonic clock',latency,1),
    'size': ('struct','calcsize','budget packed bytes per item before allocation',lambda m:m.calcsize('<3d'),24),
    'join': ('pandas','merge','join records with explicit key cardinality',lambda m:m.merge(m.DataFrame({'id':[1,2]}),m.DataFrame({'id':[2,3]}),validate='1:1').id.iloc[0],2),
    'search': ('bisect','bisect_left','locate the first matching sorted threshold',lambda m:m.bisect_left([1,3,5],4),2),
    'grid': ('itertools','product','enumerate bounded factor combinations',lambda m:len(list(m.product([1,2],repeat=3))),8),
    'text': ('unicodedata','normalize','canonicalize Unicode before token or duplicate checks',lambda m:len(m.normalize('NFC','e\u0301')),1),
    'padseq': ('numpy','pad','align sequence lengths while retaining a separate mask',lambda m:m.pad([1,2],(0,2)).size,4),
    'units': ('sympy.physics.units','convert_to','convert compatible physical quantities',lambda m:float(m.convert_to(m.inch,m.millimeter)/m.millimeter),25.4),
    'algebra': ('sympy','solve','solve an explicit relation on trusted numeric fixtures',lambda m:m.solve(2*m.Symbol('x')-6)[0],3),
    'length': ('decimal','Decimal','retain exact decimal lengths in one unit',lambda m:m.Decimal('3.5')-m.Decimal('1.2'),2.3),
    'interval': ('numpy','logical_and','apply lower and upper bounds to valid finite values',lambda m:m.logical_and(m.array([1,2,3])>=2,m.array([1,2,3])<=3).sum(),2),
    'scalar': ('numpy','multiply','evaluate the stated load law across a vector of conditions',lambda m:m.multiply([2,3],[4,5]).sum(),23),
    'balance': ('math','fsum','accumulate signed contributions and expose a residual',lambda m:m.fsum([1e16,1,-1e16]),1),
    'ratio': ('math','prod','combine signed stage ratios or efficiency factors',lambda m:m.prod([-.5,-.25]),.125),
    'integer': ('math','lcm','calculate the repeating tooth sequence',lambda m:m.lcm(12,18),36),
    'life': ('numpy','power','evaluate an explicit power law only inside its calibrated range',lambda m:m.power([2.],3)[0],8),
    'angular': ('numpy','deg2rad','convert phase samples into radians',lambda m:m.deg2rad(180),math.pi),
    'angle': ('numpy','arctan2','resolve a signed angle in the correct quadrant',lambda m:m.arctan2(1,0),math.pi/2),
    'unwrap': ('numpy','unwrap','remove phase jumps only for adequately sampled motion',lambda m:m.unwrap([3.,-3.])[1],2*math.pi-3),
    'rot': ('scipy.spatial.transform','Rotation.apply','map a vector between declared frames',lambda m:m.Rotation.from_euler('z',90,degrees=True).apply([1,0,0])[1],1),
    'axis': ('scipy.spatial.transform','Rotation.from_rotvec','compose a rotation about a normalized joint axis',lambda m:m.Rotation.from_rotvec([0,0,math.pi]).apply([1,0,0])[0],-1),
    'cross': ('numpy','cross','evaluate a moment from arm and force vectors',lambda m:m.cross([2,0,0],[0,3,0])[2],6),
    'dot': ('numpy','dot','contract paired vectors with consistent units',lambda m:m.dot([2,3],[4,5]),23),
    'norm': ('numpy.linalg','norm','measure a vector magnitude or scaled residual',lambda m:m.norm([3,4]),5),
    'det': ('numpy.linalg','det','test signed orientation from the Jacobian',lambda m:m.det([[0,1],[1,0]]),-1),
    'solve': ('scipy.linalg','solve','solve a square linear system and recheck residuals',lambda m:m.solve([[2,1],[1,2]],[4,5])[1],2),
    'svd': ('numpy.linalg','svd','diagnose near singular or weakly observed directions',lambda m:m.svd([[3,0],[0,1]],compute_uv=False)[0],3),
    'rank': ('numpy.linalg','matrix_rank','count independent equations at the stated tolerance',lambda m:m.matrix_rank([[1,2],[2,4]]),1),
    'sparse': ('scipy.sparse.linalg','spsolve','solve an assembled sparse system after boundary conditions',lambda m:m.spsolve(import_module('scipy.sparse').diags([2.,3.],format='csr'),[6.,12.])[1],4),
    'eigen': ('scipy.linalg','eigh','recover real modes of a symmetric system',lambda m:m.eigh([[2,-1],[-1,2]],eigvals_only=True)[0],1),
    'fit': ('scipy.optimize','least_squares','fit a residual vector with bounds and inspect the error',lambda m:m.least_squares(lambda x:[x[0]-3], [1.]).x[0],3),
    'root': ('scipy.optimize','brentq','locate a bracketed scalar zero on a continuous interval',lambda m:m.brentq(lambda x:x*x-4,0,3),2),
    'optimum': ('scipy.optimize','minimize','optimize an explicit objective under constraints',lambda m:m.minimize(lambda x:(x[0]-3)**2,[0.],bounds=[(0,2)]).x[0],2),
    'milp': ('scipy.optimize','milp','choose feasible integer quantities under capacity bounds',lambda m:m.milp([-1.],integrality=[1],bounds=m.Bounds([0],[2.5])).x[0],2),
    'pareto': ('numpy','all / any','compare objective vectors for strict dominance after normalization',lambda m:int(m.all(m.array([1,2])<=[1,3]) and m.any(m.array([1,2])<[1,3])),1),
    'quad': ('scipy.integrate','quad','integrate a scalar rate over a bounded domain',lambda m:m.quad(lambda x:x*x,0.,3.)[0],9),
    'ode': ('scipy.integrate','solve_ivp','integrate a state derivative with explicit error controls',lambda m:m.solve_ivp(lambda t,y:-y,(0,1),[1.],rtol=1e-10,atol=1e-12).y[0,-1],1/math.e),
    'event': ('scipy.integrate','solve_ivp events','localize a threshold crossing in continuous time',trigger,2),
    'interp': ('scipy.interpolate','PchipInterpolator','interpolate monotone samples without silent extrapolation',lambda m:m.PchipInterpolator([0,1,2],[0,2,4],extrapolate=False)(.5),1),
    'cubic': ('scipy.interpolate','CubicHermiteSpline','interpolate positions with prescribed endpoint velocities',lambda m:m.CubicHermiteSpline([0,1],[0,1],[0,0])(.5),.5),
    'spline': ('scipy.interpolate','make_interp_spline','construct a spline and inspect knots and derivatives',lambda m:m.make_interp_spline([0,1,2,3],[0,1,4,9])(1.5),2.25),
    'deriv': ('numpy','gradient','compute a sampled derivative with stated spacing',lambda m:m.gradient([0.,1.,4.])[1],2),
    'signal': ('scipy.signal','freqresp','compare a linear response over angular frequency',lambda m:abs(m.freqresp(([1.],[1.,1.]),[1.])[1][0]),math.sqrt(.5)),
    'resample': ('scipy.signal','resample_poly','filter before decimation and inspect the new sample grid',lambda m:len(m.resample_poly([1.,-1.]*8,1,2)),8),
    'fft': ('scipy.fft','rfft','resolve real signal bins at a known sample rate',lambda m:abs(m.rfft([0,1,0,-1])[1]),2),
    'corr': ('scipy.signal','correlate','estimate lag with a declared sign convention',lambda m:m.correlate([0.,1.,0.],[1.,0.,0.]).argmax()-2,1),
    'peaks': ('scipy.signal','find_peaks','extract local peaks with explicit prominence',lambda m:len(m.find_peaks([0,1,0,2,0])[0]),2),
    'stats': ('statistics','stdev','measure spread on independent replicate values',lambda m:m.stdev([1,2,3]),1),
    'robust': ('scipy.stats','median_abs_deviation','flag deviations robustly before investigating outliers',lambda m:m.median_abs_deviation([1,2,3,100]),1),
    'mean': ('numpy','average','calculate explicitly weighted contributions',lambda m:m.average([1,3],weights=[1,3]),2.5),
    'quantile': ('numpy','quantile','estimate a quantile with a named convention',lambda m:m.quantile([0,1,2,3],.5,method='linear'),1.5),
    'cov': ('numpy','cov','propagate dependence using paired observations',lambda m:m.cov([[1,2,3],[2,4,6]])[0,1],2),
    'sample': ('numpy.random','default_rng','replay seeded draws and record the generator version',lambda m:int(m.default_rng(1).permutation(5)[0]),4),
    'lhs': ('scipy.stats.qmc','LatinHypercube','stratify independent model inputs',lambda m:len(set((m.LatinHypercube(2,seed=1).random(4)[:,0]*4).astype(int))),4),
    'survival': ('scipy.stats','weibull_min.sf','check a parametric survival curve against an independent fit',lambda m:m.weibull_min.sf(1.,2.),1/math.e),
    'split': ('sklearn.model_selection','GroupKFold','separate related families before training or scoring',lambda m:len(next(m.GroupKFold(2).split([[0],[1],[2],[3]],groups=[1,1,2,2]))[1]),2),
    'gp': ('sklearn.gaussian_process','GaussianProcessRegressor','fit and check a small posterior with fixed hyperparameters',probe_gain,2),
    'ranker': ('scipy.stats','rankdata','rank candidate scores and expose ties',lambda m:m.rankdata([3,1,2])[0],3),
    'near': ('scipy.spatial','cKDTree.query','find nearby candidates before exact geometry or identity checks',lambda m:m.cKDTree([[0,0],[4,0]]).query([3,0])[0],1),
    'polygon': ('scipy.spatial','ConvexHull','bound planar points before checking exact contours and holes',lambda m:m.ConvexHull([[0,0],[2,0],[0,2]]).volume,2),
    'profile': ('numpy','sin / cos','sample parametric flank coordinates from the roll angle',lambda m:m.sin(math.pi/2)-math.pi/2*m.cos(math.pi/2),1),
    'draw': ('ezdxf','Drawing.modelspace','create dimension witnesses in drawing units',dxf,5),
    'step': ('cadquery','exporters.export / importers.importStep','round-trip STEP solids and compare mass properties',exchange,1000),
    'sketch': ('cadquery','Sketch.rect','build a closed profile in sketch coordinates',lambda m:m.Sketch().rect(2,3).val().Area(),6),
    'wire': ('cadquery','Workplane.close','construct and inspect a closed wire before extrusion',lambda m:m.Workplane().polyline([(0,0),(2,0),(0,2)]).close().val().Length(),4+math.sqrt(8)),
    'helix': ('cadquery','Wire.makeHelix','form a pitch and handedness witness for one start',lambda m:m.Wire.makeHelix(1.5,4.5,2).endPoint().z,4.5),
    'pad': ('cadquery','Workplane.extrude','sweep a planar profile along the local normal',lambda m:m.Workplane().rect(2,3).extrude(4).val().Volume(),24),
    'pocket': ('cadquery','Workplane.cutBlind','cut a depth-limited pocket and measure remaining volume',lambda m:voxel(m).faces('>Z').workplane().rect(2,2).cutBlind(-1).val().Volume(),60),
    'drill': ('cadquery','Workplane.hole','cut the through portion and inspect the bore',lambda m:voxel(m).faces('>Z').workplane().hole(2).val().Volume(),64-4*math.pi),
    'revolve': ('cadquery','Workplane.revolve','revolve a section about a declared axis',lambda m:m.Workplane('XZ').rect(2,3,centered=False).revolve(360,(0,0),(0,1)).val().Volume(),12*math.pi),
    'sweep': ('cadquery','Workplane.sweep','transport a profile along a path',lambda m:m.Workplane().circle(1).sweep(m.Workplane('XZ').lineTo(0,3)).val().Volume(),3*math.pi),
    'loft': ('cadquery','Workplane.loft','blend ordered sections and check solid volume',lambda m:m.Workplane().circle(1).workplane(offset=3).circle(2).loft().val().Volume(),7*math.pi),
    'fillet': ('cadquery','Workplane.fillet','round selected edges and check topology',lambda m:voxel(m).edges('|Z').fillet(.5).faces().size(),10),
    'chamfer': ('cadquery','Workplane.chamfer','bevel selected edges with explicit distances',lambda m:voxel(m).edges('|Z').chamfer(.5).faces().size(),10),
    'shell': ('cadquery','Workplane.shell','offset walls around a removed face',lambda m:voxel(m).faces('>Z').shell(-1).val().Volume(),52),
    'pattern': ('cadquery','Workplane.rarray','place points on a rectangular grid',lambda m:m.Workplane().rarray(2,3,3,2).size(),6),
    'polar': ('cadquery','Workplane.polarArray','space centers around a common axis',lambda m:m.Workplane().polarArray(4,0,360,6).size(),6),
    'mirror': ('cadquery','Workplane.mirror','reflect an asymmetric position through a plane',lambda m:voxel(m).translate((4,0,0)).mirror('YZ').val().Center().x,-4),
    'boolean': ('cadquery','Workplane.intersect / union','combine solids and measure the overlap',lambda m:voxel(m).intersect(voxel(m).translate((2,0,0))).val().Volume(),32),
    'section': ('cadquery','Workplane.section','intersect solid geometry with a plane',lambda m:voxel(m).section().val().Area(),16),
    'distance': ('cadquery','Shape.distance','measure the closest distance between two exact shapes',lambda m:voxel(m).val().distance(voxel(m).translate((7,0,0)).val()),3),
    'thickness': ('cadquery','Shape.distance','measure local separation of the two bounding surfaces',lambda m:voxel(m).faces('>Z').val().distance(voxel(m).faces('<Z').val()),4),
    'validity': ('cadquery','Shape.isValid','screen kernel topology before independent manifold checks',lambda m:int(voxel(m).val().isValid()),1),
    'volume': ('cadquery','Shape.Volume','integrate closed solid volume in the model unit',lambda m:voxel(m).val().Volume(),64),
    'area': ('cadquery','Shape.Area','measure exact face area',lambda m:voxel(m).faces('>Z').val().Area(),16),
    'center': ('cadquery','Shape.Center','locate a homogeneous solid centroid',lambda m:voxel(m).translate((3,0,0)).val().Center().x,3),
    'inertia': ('cadquery','Shape.matrixOfInertia','compute centroidal inertia at unit density',lambda m:m.Shape.matrixOfInertia(voxel(m).val())[0][0],64*32/12),
    'bounds': ('cadquery','Shape.BoundingBox','obtain axis-aligned broad-phase extents',lambda m:voxel(m).val().BoundingBox().xlen,4),
    'mesh': ('cadquery','Shape.tessellate','sample a boundary mesh before higher-order mesh checks',lambda m:len(voxel(m).val().tessellate(.1)[1]),12),
    'project': ('cadquery','Vector.projectToPlane','project a witness into a declared view plane',lambda m:m.Vector(1,2,3).projectToPlane(m.Plane.XY()).z,0),
}


@lru_cache
def routes():
    with MAP.open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    mapping = {row['case']: (row['title'],row['operation']) for row in rows}
    if len(rows)!=1040 or len(mapping)!=1040 or any(tool not in TOOLS for _,tool in mapping.values()):
        raise ValueError('Incomplete or duplicate annual technology mapping')
    return mapping


def operation(row):
    if 'B.' in row['id']:
        return 'diff'
    if row['phase']==11:
        return ('hash','diff','packages','backup')[int(row['id'].split('.')[1])-1]
    title, key = routes()[row['requirement']]
    if title!=row['title']:
        raise ValueError('Review technology for '+row['requirement'])
    return key


def describe(row):
    mod, api, purpose, _, _ = TOOLS[operation(row)]
    return f'{mod}.{api} to {purpose}'


def run(key):
    mod, api, purpose, fn, expected = TOOLS[key]
    package = mod.split('.')[0]
    version = platform.python_version() if package in sys.stdlib_module_names else metadata.version(
        {'sklearn':'scikit-learn'}.get(package,package))
    measured = float(fn(import_module(mod)))
    if not math.isfinite(measured):
        raise ValueError('Nonfinite trial result')
    return dict(operation=key,api=mod+'.'+api,version=version,scope=purpose,
                expected=expected,observed=measured,passed=math.isclose(measured,expected,rel_tol=1e-7,abs_tol=1e-9))


def trials(keys):
    results = []
    for key in sorted(set(keys)):
        try:
            results.append(run(key))
        except Exception as exc:
            results.append(dict(operation=key,passed=False,error=f'{type(exc).__name__}: {exc}'))
    return results


def role(row):
    if 'B.' in row['id']:
        return 'integration'
    return 'review' if row['phase']>=10 else 'implementation'


def criterion(row):
    return (f"{role(row)} {row['id']} · Evaluate {describe(row)}. "
            "Record the actual route, version, call site, baseline, result, rejected input and tested artifact.")


def instructions(row):
    task, kind = row['id'], role(row)
    choice = {
        'integration': 'Use mode integration. Replay every listed worker on the combined candidate. Show the change through the normal application and after reopening. Preserve report-only scope where specified.',
        'review': 'Use mode review. Independently reproduce the result on the exact candidate. Keep the product unchanged and return any repair to its author.',
        'implementation': 'Extend Forge or use a maintained API first. Choose extend, api, adapt, reconstruct or custom. For a new implementation show why the closest existing option lost on correctness, terms or measured cost.'
    }[kind]
    guard = ('The specialist hold remains binding. This isolated trial cannot lift it. Obtain a new independent control before credit. '
             if row.get('selection',{}).get('status')=='held' else '')
    return f"""## Existing technology and visible result

[reuse] {criterion(row)}
{guard}{choice} Reuse the previous stage's decision unless inputs, terms or evidence changed. Inspect the named Forge path and the current specialist selection. A missing comparison pin does not justify a rewrite. Check notices, dependencies, license, packaging, maintenance and rollback. For closed features use only permitted behavioral observations and independent implementation. Never bypass access controls or recover private source.

Run the optional local API check with python3 -B scripts/plan.py --annual probe {task}
This tests one operation only. Never count a probe as delivery. Record the user action, expected versus observed values with units or exact states, rejection and first divergence in a small tracked file under docs/reports/{task}/. Use the evidence command in docs/engineering/annual/RESULTS.md to populate the [reuse] check on the tested commit. Use sources_and_rights for exact provenance and permissions and decisions for the alternative and tradeoff.

Only main is permanent. Find prior work by ID and scope before starting and publishing. Resume one temporary branch and PR. Repair there, rerun checks and obtain independent review of the final head. No self-approval. Only the authorized integrator merges a reviewed B through the approved finish path, verifies receiving CI and the result on main, records tips and retires preserved branches without open dependencies. Record any blocker, owner and resume condition on the same PR.
"""


def verify_result(data, criteria, read):
    """Check one structured return against its tested tree. Also embedded in the offline CI adapter."""
    import json
    import re

    task = data['task']

    def need(ok, reason):
        if not ok:
            raise ValueError(f'{task} reuse evidence: {reason}')

    def unique_fields(pairs):
        need(len(dict(pairs))==len(pairs), 'duplicate field')
        return dict(pairs)

    def concrete(text):
        return (isinstance(text,str) and bool(text.strip()) and len(text)<=1500 and
                text.strip().casefold() not in {'...', 'n/a', 'na', 'none', 'todo', 'tbd', 'pass', 'passed',
                                               'ok', 'unknown', 'pending', 'placeholder', 'not run', 'skip'})

    spec = criteria.get('[reuse]', '')
    rows = [c for c in data['checks'] if c['expected'].strip().startswith('[reuse]')]
    need(isinstance(spec,str) and spec.strip() and len(rows)==1 and rows[0]['expected']=='[reuse] '+spec and rows[0]['result']=='pass',
         'supply exactly one passing [reuse] row from the trusted issue')
    check = rows[0]
    need(concrete(check['command']) and '--annual probe' not in check['command'], 'supply the product replay command')
    need(all(concrete(data[k]) for k in ('sources_and_rights','decisions')), 'record provenance and alternatives')
    try:
        result = json.loads(check['observed'], object_pairs_hook=unique_fields)
    except (TypeError,json.JSONDecodeError) as exc:
        raise ValueError(f'{task} needs a structured reuse result') from exc
    fields = {'mode','technology','version','entry','alternative','before','after','rejection','artifact','blob'}
    need(isinstance(result,dict) and set(result)==fields and all(concrete(v) for v in result.values()),
         'missing or empty result field')
    modes = {'implementation':('extend','api','adapt','reconstruct','custom'),
             'integration':('integration',), 'review':('review',)}
    need(result['mode'] in modes.get(spec.split()[0], ()), 'wrong role or unsupported route')
    need(result['alternative'].strip().casefold()!=result['technology'].strip().casefold(),
         'identify a distinct approach considered')
    need(result['after'].strip().casefold()!=result['rejection'].strip().casefold(), 'report the adverse result separately')
    name = result['artifact']
    need(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,119}',name)
         and name not in {'return.json','bundle.json','handoff.json'}, 'use a dedicated evidence file in the task report')
    path = f'docs/reports/{task}/{name}'
    need(re.fullmatch('[0-9a-f]{40}',data['tested']) and re.fullmatch('[0-9a-f]{40}',result['blob']), 'invalid Git ID')
    line = read('ls-tree','-l',data['tested'],'--',path)
    need(re.fullmatch(r'100644 blob '+result['blob']+r' +[1-9][0-9]*\t'+re.escape(path),line),
         'artifact absent, empty, changed or unsafe at tested commit')
    return result
