"""Collate a release after build, test, gates, gui, benchmark, preview and capture."""
import json,re,hashlib,sys
from pathlib import Path

root=Path(__file__).resolve().parents[1]
reports=root/'reports'
cases=json.loads((reports/'test-results.json').read_text())['cases']
assert len(cases)==20
rows=[]
def append(feature,status,evidence):
    rows.append(dict(feature=feature,status=status,evidence=evidence,tier='A1'))
def verified(feature,file,marker):
    content=(reports/file).read_text()
    assert marker in content and 'Traceback' not in content,(file,marker)
    append(feature,'pass',f'reports/{file} • {marker}')

for name,key in [('Projection gate','G1'),('Tool commit gate','G2'),('Pointer gate','G3')]:
    verified(name,'gate3.log' if key=='G3' else 'gates.log',key+' PASS')
for file in ('fresh-test.log','native.log'):
    verified('Native suite on '+('fresh build' if file.startswith('fresh') else 'distributed file'),file,'PASS 20/20')
for k,title in enumerate(['Initial carrier','Add cubes','Move','Rotate','Scale','Face selection',
    'Extrude','Extrude again','Subdivide','Delete','Reset','Independent camera','Projection oracle',
    'Clipping','Frontmost ray pick','Dynamic statistics','Persistent edits','Budgets and empty selections',
    'Native runtime audit','Reproducibility'],1):
    key=f'T{k:02}'
    append(title,'pass',f'reports/test-results.json {key} • '+cases[key])
for name,file,marker in [
    ('Stress','engine.log','PASS stress: 1000 transitions'),
    ('Sphere and duplicate','engine.log','PASS extra: Icosphere'),
    ('Plane, XYZ, pixel switch and model-only export','native.log','PASS extra: Plane'),
    ('Toolbar, outliner and viewport coordinates','native.log','PASS dispatch 110'),
    ('Native F3 cursor tool in Blender GUI','gui.log','GUI PASS'),
    ('F3 previous item shortcut','gui.log','F3 REPEAT 1'),
    ('Outer perspective clicks','gui.log','PERSPECTIVE PASS'),
    ('Host undo','gui.log','UNDO PASS'),
    ('Edit after reopening saved GUI file','resume.log','GUI REOPEN PASS'),
    ('Click to evaluated mesh','resume.log','TIMING PASS'),
    ('Headless command and display timings','benchmark.md','7 mixed levels'),
    ('Pixel triangle coverage','pixels.log','PASS square'),
    ('Pixel depth resolution','pixels.log','PASS crossing planes'),
    ('Fragment guard','pixels.log','PASS vector fallback'),
    ('Still renders','preview.log','pixels.png'),
    ('Blender window demo frames','capture.log','CAPTURE PASS')]:
    verified(name,file,marker)
append('Physical input by a person','unverified','Real GUI with Blender event simulation. No manual participant.')
append('Versions other than 4.5.17 and other platforms','unverified','Tested on macOS arm64 only.')
append('Continuous drag or gizmo editing','not_implemented','One click per native tool invocation.')
append('Nested node editor and recursive monitor','not_implemented','The renderer models a single inner scene.')
(reports/'feature-status.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
# Preserve measurements and operator output while omitting local home and random temp paths.
for logfile in reports.glob('*.log'):
    data=logfile.read_text().replace(str(root),'<repo>')
    data=re.sub(r'/var/folders/[^/]+/[^/]+/T/(?:tmp[^/]+/)?','<temp>/',data)
    logfile.write_text(data)
files=sorted(p for p in (root/'dist').iterdir() if p.is_file() and p.suffix in ('.blend','.mp4','.png'))
(reports/'SHA256SUMS').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  dist/{p.name}\n' for p in files))
print(f'Checked {len(rows)} features and hashed {len(files)} files')
