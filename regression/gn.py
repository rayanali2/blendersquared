#!/usr/bin/env python3
"""Convenience wrapper. No third-party modules required."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parent
B=os.environ.get('BLENDER') or next((str(p) for p in (
    ROOT.parents[2]/'work/reg/Blender.app/Contents/MacOS/Blender',
    Path('/Applications/Blender.app/Contents/MacOS/Blender')) if p.is_file()),None) or shutil.which('blender')
if not B:raise SystemExit('Set BLENDER to the stock Blender 5.3.1 executable')
BASE=[B,'--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python']

def read(p):
    return json.loads(p.read_text())

def hashfile(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def run(src,out,code=None):
    args=BASE+[str(ROOT/'extension/runner.py'),'--',str(src), '--out',str(out)]
    proc=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if code is None or proc.returncode!=code:print(proc.stdout)
    if code is None:return proc.returncode
    assert proc.returncode==code,(src,proc.returncode,code)
    return read(out/'summary.json')

def validate(folder,out,code):
    rows=run(ROOT/folder,out,code)
    assert len(rows)==len(list((ROOT/folder).glob('*.json')))
    for row in rows:
        name=row['case']
        c=read(ROOT/folder/(name+'.json'))
        assert row['status']==c['expected'],row
        print('PASS',name,row['status'],row.get('reasons',row.get('error')))
        if 'metrics' in row:
            assert row['old']['inputs']==row['new']['inputs']
            assert row['old']['stack']==row['new']['stack']
    return rows

def verify():
    tracked=[*ROOT.glob('fixtures/*.blend'),*ROOT.glob('differences/*.blend'),*ROOT.glob('cases/*.json')]
    before={p:hashfile(p) for p in tracked}
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp)
        suite=validate('cases',t/'cases',2)
        assert sum(r['status']=='different' for r in suite)==3
        print('Build',suite[0]['blender'],suite[0]['build'])
        for row in suite:
            if row['case']=='tube-missing':
                assert [row[s]['components'] for s in ('old','new')]==[1,2]
                assert [row[s]['vertices'] for s in ('old','new')]==[10,12]
            if row['case']=='retessellation':
                assert [row[s]['vertices'] for s in ('old','new')]==[16,52]
                assert len(row['old']['stack'])==2
            if row['status']!='different':continue
            name=row['case']
            for idx,p in enumerate((Path(row['difference']),ROOT/'differences'/Path(row['difference']).name)):
                replay,=run(p,t/f'{name}-{idx}',2)
                assert replay['status']=='different' and replay['signature']==row['signature']
                assert replay['metrics']==row['metrics']
            print('PASS replay fresh and shipped',name,row['signature'])
        validate('tests/errors',t/'errors',3)
        validate('tests/probes',t/'probes',2)
        ret=run(ROOT/'cases/unchanged.json',t/'green',0)
        assert ret[0]['status']=='pass'
        # An accepted hash is only valid for the exact recorded configuration.
        c=read(ROOT/'cases/tube-missing.json')
        c['fixture']=str((ROOT/'cases'/c['fixture']).resolve())
        c['accepted_signature']=next(r['signature'] for r in suite if r['case']=='tube-missing')
        p=t/'intent.json'
        p.write_text(json.dumps(c))
        assert run(p,t/'accepted',0)[0]['accepted']
        c['samples']+=1
        p.write_text(json.dumps(c))
        assert not run(p,t/'expired',2)[0]['accepted']
        print('PASS approval changes only the reviewed comparison')
        result=subprocess.run(BASE+[str(ROOT/'tests/extension_check.py')],capture_output=True,text=True)
        if result.returncode:print(result.stdout,result.stderr)
        assert result.returncode==0 and 'PASS Run Suite' in result.stdout
        print('PASS extension operators and stale-file guards')
    assert all(hashfile(p)==sha for p,sha in before.items())
    print('PASS fixtures, manifests and saved differences byte-identical after verification')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=('run','verify','open'))
    p.add_argument('path',type=Path,nargs='?')
    p.add_argument('--out',type=Path,default=ROOT/'runs')
    a=p.parse_args()
    if a.action=='verify':verify()
    elif a.action=='open':
        target=a.path or ROOT/'differences/tube-missing.difference.blend'
        os.execl(B,B,'--disable-autoexec',str(target.resolve()))
    else:sys.exit(run(a.path or ROOT/'cases',a.out))
