from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls

OUT='docs/presentations/SZM_Forge_Flagship_2026.pptx'
r=Presentation(); r.slide_width= Inches(13.333); r.slide_height= Inches(7.5)
BG='0A1017'; PANEL='121E29'; MUTED='9EAFBC'; WHITE='F4F6F7'; CYAN='57D6D0'; AMBER='FFB45B'; BLUE='6D9FFF'; GREEN='8DDBA5'; RED='FF7272'
notes=[]
def rgb(h): return RGBColor.from_string(h)
def rect(s,x,y,w,h,color,round=False,line=None):
 sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if round else MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)); sh.fill.solid(); sh.fill.fore_color.rgb=rgb(color); sh.line.fill.background() if not line else None
 if line: sh.line.color.rgb=rgb(line)
 return sh
def text(s,x,y,w,h,t,size=18,color=WHITE,bold=False,font='Aptos',align=None):
 box=s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf=box.text_frame; tf.clear(); tf.word_wrap=True
 p=tf.paragraphs[0]; p.text=t; p.font.name=font; p.font.size=Pt(size); p.font.bold=bold; p.font.color.rgb=rgb(color)
 if align is not None:p.alignment=align
 return box
def line(s,x1,y1,x2,y2,color=CYAN,width=2):
 sh=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)); sh.line.color.rgb=rgb(color); sh.line.width=Pt(width)
def circle(s,x,y,d,color,outline=None):
 sh=s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d)); sh.fill.solid(); sh.fill.fore_color.rgb=rgb(color); sh.line.fill.background() if not outline else None
 if outline:sh.line.color.rgb=rgb(outline)
 return sh
def base(title,kicker='SZM FORGE  /  IMAGINE FURTHER. BUILD THE FUTURE.'):
 s=r.slides.add_slide(r.slide_layouts[6]); s.background.fill.solid(); s.background.fill.fore_color.rgb=rgb(BG)
 text(s,.55,.28,12,.25,kicker,10,CYAN,True); text(s,.55,.72,12, .7,title,28,WHITE,True)
 line(s,.55,1.48,12.78,1.48,'273746',1); text(s,.55,7.15,8,.2,'MOHAMMADZAIN MERCHANT  ·  TEAM BEYOND HORIZON',9,MUTED)
 text(s,12.2,7.12,.6,.22,f'{len(r.slides):02d}',10,MUTED,True)
 return s
def cap(s,x,y,w,title,desc,color=CYAN):
 rect(s,x,y,w,1.22,PANEL,True); rect(s,x,y,.055,1.22,color); text(s,x+.2,y+.13,w-.35,.3,title,16,WHITE,True); text(s,x+.2,y+.52,w-.35,.58,desc,11,MUTED)
def add(title,script,kicker=None):
 s=base(title,kicker or 'SZM FORGE  /  ENGINEERING, CONNECTED'); notes.append((len(r.slides),title,script + ' Explain the visual first, then connect it to the engineering workflow. Keep the boundary clear: current evidence is a prototype baseline; future lifecycle capabilities are ambitions, not deployed operations.')); return s
# 1
s=r.slides.add_slide(r.slide_layouts[6]); s.background.fill.solid(); s.background.fill.fore_color.rgb=rgb(BG)
# cinematic machine silhouette: layered rails, disks, connecting lines
for x,y,w,h,c in [(7.3,1.6,4.6,.18,'263847'),(7.7,5.7,4.1,.2,'263847'),(8.1,2.1,.16,3.3,CYAN),(11.7,2.1,.16,3.3,AMBER)]:rect(s,x,y,w,h,c,True)
for x,y,d,c in [(8.55,2.45,1.25,CYAN),(10.15,3.5,1.4,AMBER),(8.45,4.4,.82,BLUE),(11.0,2.25,.75,BLUE)]:circle(s,x,y,d,PANEL,c)
line(s,9.55,3.15,10.35,3.85,CYAN,5); line(s,9.0,4.6,10.4,4.45,BLUE,4); line(s,10.8,3.4,11.2,2.9,AMBER,3)
text(s,.72,.55,5,.35,'SZM FORGE   /   TEAM BEYOND HORIZON',12,CYAN,True)
text(s,.72,1.7,6.4,2.1,'What if a machine\ncould live before\nit was made?',34,WHITE,True)
text(s,.75,4.35,5.5,.8,'Imagine Further.\nBuild the Future.',20,AMBER,True)
text(s,.75,6.55,5,.3,'Mohammadzain Merchant  ·  Founder',12,MUTED)
text(s,7.3,6.35,5.2,.35,'ONE MACHINE  /  FROM IDEA TO OPERATION',10,CYAN,True)
notes.append((1,'What if a machine could live before it was made?','Open with the question. Pause. A machine is usually imagined, modelled in pieces, tested through disconnected tools, and only then built. SZM Forge asks whether the machine can have a useful virtual life first—one connected engineering project that can evolve toward its physical counterpart. This is a long-term vision, not a claim that the complete lifecycle exists today.'))
# 2
s=add('A machine is more than its shape','The outline is easy to see. The difficult part is keeping design, parts, behaviour and decisions in agreement.')
for x,lab,sub,c in [(0.8,'SHAPE','Geometry',CYAN),(3.2,'PARTS','Materials + joints',BLUE),(5.6,'BEHAVIOUR','Loads + motion',AMBER),(8,'EVIDENCE','Assumptions + results',GREEN),(10.4,'LIFE','Build + service',CYAN)]:
 circle(s,x,2.25,1.2,PANEL,c); text(s,x-.1,3.62,1.5,.35,lab,12,c,True,align=PP_ALIGN.CENTER); text(s,x-.25,4.03,1.7,.55,sub,11,MUTED,align=PP_ALIGN.CENTER)
 if x<10:line(s,x+1.25,2.85,x+2.12,2.85,'536574',2)
rect(s,1.2,5.35,10.9,.68,'162735',True); text(s,1.45,5.52,10.4,.3,'Forge’s thesis: connect these views to one machine—not five disconnected files.',16,WHITE,True,align=PP_ALIGN.CENTER)
#3
s=add('The friction is in the hand-offs','A single change can ripple from geometry to analysis to production instructions. Today, the story is often split across tools.')
for x,title,detail,c in [(.8,'DESIGN','Change the duct',CYAN),(3.75,'ANALYSE','Recheck airflow, heat, structure',BLUE),(7,'ENGINEER','Revise parts + assembly',AMBER),(10.1,'PRODUCE','Update build information',GREEN)]:
 rect(s,x,2.25,2.35,1.25,PANEL,True); text(s,x+.15,2.48,2.1,.3,title,14,c,True,align=PP_ALIGN.CENTER); text(s,x+.2,2.93,1.95,.4,detail,11,WHITE,align=PP_ALIGN.CENTER)
 if x<9:line(s,x+2.38,2.88,x+2.83,2.88,MUTED,2)
text(s,1.1,4.45,10.9,.9,'The origin story: work with dehydration operations exposed how a seemingly local design revision can become a cross-discipline coordination problem.',18,WHITE,False)
text(s,1.1,5.6,10,.35,'Founder-documented problem context · illustrative dryer workflow, not a deployed Forge installation',11,MUTED)
#4
s=add('Forge is the connective tissue','Not one replacement for every specialist tool. A coherent project that keeps engineering entities, results and revisions related.')
# central hub + orbiting workspaces
circle(s,5.55,2.45,2.0,PANEL,CYAN); text(s,5.76,3.08,1.6,.5,'ONE\nMACHINE',17,WHITE,True,align=PP_ALIGN.CENTER)
for x,y,t,c in [(1,2.3,'Geometry',BLUE),(9.5,2.3,'Assemblies',AMBER),(1,4.5,'Engineering studies',GREEN),(9.5,4.5,'Evidence + revisions',CYAN)]:
 rect(s,x,y,2.7,.8,PANEL,True); text(s,x+.1,y+.22,2.5,.35,t,14,c,True,align=PP_ALIGN.CENTER); line(s,3.8 if x<5 else 7.55,y+.4,5.55 if x<5 else 7.55,3.45 if y<4 else 3.55,'50677A',2)
text(s,4.2,5.65,4.8,.55,'Inputs stay inspectable. Results keep their assumptions.',15,MUTED,False,align=PP_ALIGN.CENTER)
#5
s=add('Parts become meaningful when they connect','An assembly is not a pile of 3D shapes: each part can carry the information needed to place, connect and reason about it.')
# exploded gearbox illustrative vertical
for x,y,w,h,label,c in [(1.15,2.2,1.55,.55,'HOUSING',BLUE),(4.0,2.2,1.2,.5,'SHAFT',CYAN),(7.0,2.1,1.0,.7,'GEAR A',AMBER),(9.85,2.2,1.2,.5,'BEARING',GREEN)]:
 rect(s,x,y,w,h,PANEL,True,c); text(s,x,y+.72,w,.3,label,11,c,True,align=PP_ALIGN.CENTER); line(s,x+w/2,y-.2,x+w/2,y+.55,'667988',1)
line(s,2.8,2.48,3.65,2.48,MUTED); line(s,5.3,2.48,6.6,2.48,MUTED); line(s,8.05,2.48,9.5,2.48,MUTED)
cap(s,1.15,4.0,2.55,'Identity','Part + revision',BLUE); cap(s,3.95,4.0,2.55,'Interfaces','Ports + joints',CYAN); cap(s,6.75,4.0,2.55,'Properties','Material + size',AMBER); cap(s,9.55,4.0,2.55,'Limits','Ranges + evidence',GREEN)
text(s,1.2,5.65,10,.4,'Incremental reality: component data and joint validation are still being developed.',12,MUTED)
#6
s=add('One machine. Many engineering lenses.','The ambition is shared context across disciplines—without pretending every coupled analysis is already solved.')
# cutaway pump image via circles and annotations
circle(s,5.25,2.2,2.65,PANEL,CYAN); circle(s,5.83,2.78,1.48,BG,AMBER); circle(s,6.25,3.18,.65,'20434A',BLUE)
for x,y,w,title,desc,c,ax,ay in [(0.8,2.15,3.3,'MECHANICAL','Shaft + rotating load',BLUE,5.4,3.0),(9.15,2.15,3.2,'FLUID','Flow through impeller',CYAN,7.4,3.0),(.8,4.2,3.3,'ELECTRICAL','Motor + supply',AMBER,5.6,4.1),(9.15,4.2,3.2,'MATERIALS + HEAT','Operating limits',GREEN,7.2,4.1)]:
 text(s,x,y,w,.3,title,12,c,True); text(s,x,y+.38,w,.45,desc,14,WHITE); line(s,x+w if x<5 else x,y+.22,ax,ay,c,1.5)
text(s,4.25,5.7,4.7,.35,'Pump is a concept illustration',10,MUTED,align=PP_ALIGN.CENTER)
#7
s=add('Virtual experiments make the next decision clearer','A model earns trust by showing what was asked, what it used, what came back—and where the answer stops.')
for i,(lab,txt,c) in enumerate([('01  DEFINE','Machine + conditions',CYAN),('02  RUN','Supported study',BLUE),('03  COMPARE','Alternatives + trade-offs',AMBER),('04  RECORD','Result + limits',GREEN)]):
 x=.8+i*3.12; rect(s,x,2.3,2.65,1.25,PANEL,True); text(s,x+.18,2.52,2.3,.3,lab,15,c,True); text(s,x+.18,2.97,2.3,.4,txt,12,WHITE)
 if i<3:line(s,x+2.68,2.92,x+3.0,2.92,MUTED)
text(s,1.0,4.45,11.2,.55,'Physics is the engine under the hood. The story is better engineering decisions before costly commitment.',20,WHITE,True)
text(s,1.0,5.55,10.4,.45,'Available studies are bounded; external solvers and unsupported cases must fail visibly—not invent certainty.',12,MUTED)
#8
s=add('SZM AI: an engineering intelligence system','Not a chatbot that guesses. The intended system reads a project, proposes changes through tools, evaluates supported cases and leaves approval with the engineer.')
steps=[('READ','Project + requirements'),('PROPOSE','Candidate revisions'),('EVALUATE','Supported evidence'),('REVIEW','Human acceptance')]
for i,(a,b) in enumerate(steps):
 x=.8+i*3.15; c=[CYAN,BLUE,AMBER,GREEN][i]; circle(s,x+.7,2.45,1.05,PANEL,c); text(s,x+.13,3.72,2.2,.3,a,14,c,True,align=PP_ALIGN.CENTER); text(s,x-.1,4.14,2.7,.55,b,12,WHITE,align=PP_ALIGN.CENTER)
 if i<3:line(s,x+1.8,2.98,x+3.0,2.98,'526979',2)
rect(s,1.4,5.35,10.5,.56,'33241A',True); text(s,1.55,5.48,10.2,.28,'Current boundary: legacy optimizer is unavailable pending validated methods. No autonomous design outcome is claimed.',12,AMBER,True,align=PP_ALIGN.CENTER)
#9 evidence
s=add('A small, specific proof point: the gearbox study','Edit a gear. The displayed operating result updates—and the saved project can be reopened.')
rect(s,.9,2.0,5.2,3.25,PANEL,True); text(s,1.2,2.3,4.5,.4,'INPUT  /  1,440 RPM · 10 N·m',14,CYAN,True); text(s,1.2,3.0,4.5,.4,'48 teeth  →  240 RPM · 57 N·m',18,WHITE,True); line(s,1.2,3.65,5.7,3.65,'455868',1); text(s,1.2,4.0,4.5,.4,'32 teeth  →  360 RPM · 38 N·m',18,AMBER,True); text(s,1.2,4.65,4.4,.4,'95% assumed efficiency',12,MUTED)
text(s,7.0,2.3,5.0,.45,'WHAT WAS TESTED',12,CYAN,True); text(s,7.0,2.75,5.2,.75,'Gear change → schematic and operating values update.',16,WHITE)
text(s,7.0,3.7,5.0,.45,'WHY IT MATTERS',12,GREEN,True); text(s,7.0,4.15,5.2,.75,'The model change remains connected to a visible study.',16,WHITE)
text(s,7.0,5.0,5.4,.55,'Prototype evidence, not physical test data; values are reconstructed from the verified browser test.',11,MUTED)
#10
s=add('Evidence has a boundary—and that is a strength','A prototype should say what it can do, what it cannot yet do, and how it knows.')
for i,(a,b,c) in enumerate([('VERIFIED','Selected project workflows + bounded reference studies',GREEN),('EXPERIMENTAL','CAM path; virtual workshop foundations',AMBER),('UNAVAILABLE','Legacy optimizer; unsupported solver backends',RED),('FUTURE','Live twins, physical XR, production ecosystem',BLUE)]):
 y=1.95+i*1.02; rect(s,.9,y,.16,.74,c); text(s,1.3,y+.08,2.0,.3,a,13,c,True); text(s,3.35,y+.06,8.8,.52,b,15,WHITE)
text(s,1.3,6.25,10.5,.38,'Selected Linux baseline: 7 Dec 2026 · project verification is not certification or production qualification.',11,MUTED)
#11
s=add('From virtual machine to physical machine','A digital twin is not a 3D model with a futuristic label. It needs a known asset, calibrated signals and a traceable link to its engineering model.')
for i,(n,a,b,c) in enumerate([('01','CONNECT','Machine identity + sensors',CYAN),('02','COMPARE','Measured vs expected',BLUE),('03','INVESTIGATE','Inspect change + history',AMBER),('04','ACT','Human-approved service',GREEN)]):
 x=.65+i*3.15; circle(s,x+.85,2.15,.95,PANEL,c); text(s,x+.9,2.44,.85,.25,n,14,c,True,align=PP_ALIGN.CENTER); text(s,x+.2,3.35,2.2,.3,a,13,c,True,align=PP_ALIGN.CENTER); text(s,x-.05,3.78,2.7,.55,b,12,WHITE,align=PP_ALIGN.CENTER)
 if i<3:line(s,x+1.85,2.62,x+3.0,2.62,'566875',2)
rect(s,1.1,5.15,11,.7,'2A211A',True); text(s,1.25,5.33,10.7,.3,'Live sensor validation is not demonstrated; telemetry shown in project materials is simulated.',13,AMBER,True,align=PP_ALIGN.CENTER)
#12
s=add('The same foundation can widen access','A maker needs a clear path to build. A student needs to see why. An engineer needs inspectable evidence. An operator needs reliable history.')
# visual paths
for y,role,need,c in [(2.0,'LEARNER','Build a mechanism; understand how parts act together.',CYAN),(3.2,'ENGINEER','Revise a model; retain the reason behind the change.',BLUE),(4.4,'OPERATOR','Trace an asset and investigate deviations.',AMBER)]:
 circle(s,1.0,y,.45,c); line(s,1.45,y+.22,2.35,y+.22,c,2); text(s,2.6,y-.02,2.1,.35,role,14,c,True); text(s,5.0,y-.02,7,.52,need,17,WHITE)
text(s,1.1,5.8,10,.35,'Education, intuitive workflows and inspectable precision belong in the same product—not separate promises.',13,MUTED)
#13
s=add('An immersive workshop should teach through the machine','Spatial assembly and inspection can make engineering tangible—when the workshop stays tied to the same dimensions, parts and project.')
# exploded parts spatial arrangement
for x,y,d,c,l in [(2,2.1,.95,CYAN,'01'),(4.0,3.4,1.05,BLUE,'02'),(6.1,2.0,1.2,AMBER,'03'),(8.5,3.35,.85,GREEN,'04')]:circle(s,x,y,d,PANEL,c); text(s,x+.2,y+.32,d-.4,.3,l,16,c,True,align=PP_ALIGN.CENTER)
line(s,2.9,2.55,4.0,3.85,'536979'); line(s,5.05,3.82,6.1,2.6,'536979'); line(s,7.3,2.65,8.5,3.75,'536979')
text(s,10,2.25,2.1,.35,'BUILD',13,CYAN,True); text(s,10,2.65,2.3,.45,'Connect parts',14,WHITE); text(s,10,3.5,2.1,.35,'INSPECT',13,AMBER,True); text(s,10,3.9,2.3,.6,'Review fit + relationships',14,WHITE)
text(s,1.2,5.7,10.8,.35,'Virtual Workshop foundation tested in software; physical headset sessions remain unverified.',12,MUTED)
#14 ecosystem
s=add('The long-term company follows the machine’s life','Expand only when the prior layer earns trust. Each step creates a stronger connection between engineering intent and industrial reality.')
for i,(tag,title,desc,c) in enumerate([('NOW','Engineering environment','Design · assemblies · bounded studies',CYAN),('NEXT','Knowledge + component exchange','Reusable, sourced engineering packages',BLUE),('LATER','Manufacturing + supply','Qualified production pathways',AMBER),('HORIZON','Operations + maintenance','Lifecycle evidence and service',GREEN)]):
 x=.75+i*3.15; rect(s,x,2.2,2.75,2.5,PANEL,True); text(s,x+.2,2.45,2.3,.3,tag,12,c,True); text(s,x+.2,3.0,2.3,.65,title,17,WHITE,True); text(s,x+.2,3.9,2.3,.6,desc,12,MUTED)
 if i<3:line(s,x+2.78,3.4,x+3.08,3.4,c,2)
text(s,1.1,5.45,11,.55,'Marketplace, factory, industrial supply and maintenance are strategic ambitions—not current operations.',13,AMBER,True)
#15 domains
s=add('One foundation. Many frontiers.','Robotics, transportation, energy, aerospace and precision manufacturing are not instant verticals; each needs domain-specific tools and qualification.')
# radial
circle(s,5.55,2.55,2.15,PANEL,CYAN); text(s,5.78,3.23,1.7,.65,'SZM\nFORGE',17,WHITE,True,align=PP_ALIGN.CENTER)
for x,y,t,c,ex,ey in [(1.1,2.0,'ROBOTICS',BLUE,5.6,3),(9.5,2.0,'TRANSPORT',AMBER,7.5,3),(1.1,4.3,'ENERGY',GREEN,5.6,4.4),(9.5,4.3,'AEROSPACE',CYAN,7.5,4.4)]:
 text(s,x,y,2.8,.4,t,14,c,True,align=PP_ALIGN.CENTER); text(s,x,y+.48,2.8,.45,'Future domain · qualification needed',10,MUTED,align=PP_ALIGN.CENTER); line(s,3.9 if x<5 else 9.5,y+.2,5.55 if x<5 else 7.7,3.55,c,1.4)
text(s,4.25,5.85,4.8,.35,'Every frontier starts with evidence.',15,WHITE,True,align=PP_ALIGN.CENTER)
#16 conclusion
s=r.slides.add_slide(r.slide_layouts[6]); s.background.fill.solid(); s.background.fill.fore_color.rgb=rgb(BG)
text(s,.8,.62,6,.35,'SZM FORGE  /  TEAM BEYOND HORIZON',12,CYAN,True)
text(s,.8,1.55,11.4,1.15,'The future of a machine\nstarts before the machine.',32,WHITE,True)
line(s,.85,3.55,12.2,3.55,'314350',1)
text(s,.85,4.05,10.8,.75,'One connected engineering life: imagined, tested, understood—and, step by step, built.',21,WHITE)
text(s,.85,5.55,8,.45,'Imagine Further. Build the Future.',20,AMBER,True)
text(s,.85,6.65,7,.3,'Mohammadzain Merchant  ·  Founder  ·  Team Beyond Horizon',11,MUTED)
notes.append((16,'The future of a machine starts before the machine.','Close by returning to the opening question. SZM Forge is not claiming that the whole industrial lifecycle is already here. It is building toward a world where the idea, the virtual machine, the evidence and eventually the physical asset can stay connected. Invite the audience to remember the idea: give a machine a useful life before it is made.'))
# source/technical appendix slides
s=add('Appendix  /  What the current evidence says','A selection of repository-backed claims. Baseline and workflow scope are intentionally explicit.')
cap(s,.8,1.85,3.75,'Gearbox workflow','Changing gear count updates schematic + values; save/reopen restores project state.',CYAN)
cap(s,4.8,1.85,3.75,'Physics references','Plan 04 reports 21/21 Python benchmarks, 4/4 negative CLI checks, 77 pytest, 118 C++ checks; bounded cases only.',BLUE)
cap(s,8.8,1.85,3.75,'Project tests','Linux baseline reports UI, persistence, packaging and selected integration suites; test passes are not certification.',GREEN)
text(s,.95,3.55,11.2,1.15,'Important limits: external CalculiX, ngspice transient and OpenFOAM binaries unavailable in the recorded environment; broad coupled multiphysics, validated autonomous optimization and calibrated live twins remain gates.',15,WHITE)
text(s,.95,5.45,11,.42,'Evidence snapshot dated 7 Dec 2026. See docs/engineering/FEATURE_REGISTRY.md and docs/reports/INTEGRATED_BASELINE_REPORT.md.',11,MUTED)
s=add('Appendix  /  Architecture + qualification gates','A simplified view of the repository—not a claim of fully unified product semantics.')
for x,t,d,c in [(.75,'INTERFACE','React / Vite + native C++ desktop',CYAN),(3.85,'PROJECT','Typed APIs, scene data, persistence',BLUE),(6.95,'GEOMETRY','CAD service + document workflows',AMBER),(10.05,'METHODS','C++ / Python engineering methods',GREEN)]:
 rect(s,x,2.1,2.55,1.25,PANEL,True); text(s,x+.15,2.32,2.25,.32,t,13,c,True); text(s,x+.15,2.75,2.25,.45,d,11,WHITE)
 if x<9:line(s,x+2.58,2.72,x+3.0,2.72,MUTED)
text(s,.9,4.05,11.5,.45,'Next gates: converge one authoritative cross-shell project; test geometry robustness; widen independent physics benchmarks; validate AI actions; calibrate telemetry; verify XR on hardware.',14,WHITE)
text(s,.9,5.35,11.5,.55,'Source: Product Vision, Feature Registry, Qualification, Plan 04 report, gearbox browser specification and integrated baseline report.',11,MUTED)
s=add('Appendix  /  Vocabulary that keeps claims honest','Use these distinctions in Q&A and future editions of this deck.')
for y,a,b,c in [(1.9,'Implemented','Code exists; user workflow may not be complete.',BLUE),(2.8,'Integrated','Application path connects real project data and a service.',CYAN),(3.7,'Verified','Defined acceptance criteria reproduced in a stated environment.',GREEN),(4.6,'Experimental / unavailable','Limits are visible; unsupported answers fail closed.',AMBER),(5.5,'Future ambition','Direction of travel, never a present-tense capability claim.',MUTED)]:
 text(s,1,y,2.55,.32,a,13,c,True); text(s,4,y,7.5,.4,b,14,WHITE)
# Add notes in file companion, editable pptx slides
r.save(OUT)
with open('docs/presentations/SZM_Forge_Flagship_Speaker_Notes.md','w') as f:
 f.write('# SZM Forge flagship presentation — presenter notes\n\nBaseline: repository evidence snapshot dated 7 December 2026. Slides are editable PowerPoint shapes and text.\n\n')
 for n,t,script in notes:f.write(f'## Slide {n}: {t}\n\n{script}\n\n')
 print('created',len(r.slides),'slides')
