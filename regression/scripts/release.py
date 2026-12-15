"""Normalize machine-local paths in the bundled logs, check links and hash outputs."""
from pathlib import Path
import hashlib,json,re,zipfile
root=Path(__file__).resolve().parents[1]
for f in (root/'reports').glob('*.log'):
    s=f.read_text().replace(str(root),'<regression>').replace(str(root.parents[2]/'work/reg'),'<build>')
    s=re.sub(r'(?:/private)?/var/folders/[^/]+/[^/]+/T/(?:tmp[^/]+/|gn-regression-[^/]+/)?','<temp>/',s)
    f.write_text("\n".join(line.rstrip() for line in s.splitlines())+"\n")
p=root/'differences/summary.json'
rows=json.loads(p.read_text())
assert len(rows)==11 and sum(r['status']=='different' for r in rows)==3
for r in rows:
    assert r['status']==json.loads((root/'cases'/(r['case']+'.json')).read_text())['expected']
    if r.get('difference'):
        r['difference']=Path(r['difference']).name
        assert (p.parent/r['difference']).exists()
p.write_text(json.dumps(rows,indent=2)+'\n')
for f in [root/'README.md',*root.glob('reports/*.md')]:
    for link in re.findall(r'\]\(([^)]+)\)',f.read_text()):
        if '://' not in link:
            assert (f.parent/link).exists(),link
with zipfile.ZipFile(root/'gn_regression.zip') as z:
    for p in (root/'extension').iterdir():
        if p.is_file():assert z.read(p.name)==p.read_bytes(),p
files=[root/'gn_regression.zip',*root.glob('fixtures/*.blend'),*root.glob('differences/*.blend')]
(root/'reports/SHA256SUMS').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root)}\n' for p in sorted(files)))
print('Checked extension sources, 11 results, local links, hashes.')
