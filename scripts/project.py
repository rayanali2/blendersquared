"""Convenience entry points, run with system Python 3 from the repository."""
import os, sys, subprocess, shutil, argparse, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
BIN=(os.environ.get('BLENDER') or next((str(p) for p in [
    ROOT.parent.parent/'work/Blender.app/Contents/MacOS/Blender',
    Path('/Applications/Blender.app/Contents/MacOS/Blender')] if p.is_file()),None)
    or shutil.which('blender'))
DIST=Path('dist/Blender2.blend')

def run(script,report,blend=None,args=(),gui=False,marker=None):
    cmd=[BIN,'--factory-startup','--disable-autoexec']
    if gui:cmd+=['--enable-event-simulate']
    else:cmd+=['--background']
    if blend:cmd+=[str(blend)]
    cmd+=['--python-exit-code','1']
    if gui:cmd+=['--python-expr','import bpy;bpy.context.preferences.view.show_splash=False']
    cmd+=['--python',script]
    if args:cmd+=['--',*map(str,args)]
    print('Running',script,flush=True)
    result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=240)
    out=result.stdout
    (ROOT/'reports'/report).write_text(out)
    if result.returncode or 'Traceback (most recent call last)' in out or (marker and marker not in out):
        raise SystemExit(out+'\n'+script+' failed')
    print(out.strip())

def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['open','build','test','gui','gates','benchmark','preview','capture'])
    a=p.parse_args().action
    if not BIN:raise SystemExit('Set BLENDER to the Blender 4.5.17 executable path.')
    (ROOT/'reports').mkdir(exist_ok=True)
    if a=='open':
        os.execl(BIN,BIN,'--disable-autoexec',str(DIST))
    elif a=='build':
        run('scripts/build.py','build.log',args=['--out',DIST])
    elif a=='test':
        with tempfile.TemporaryDirectory() as d:
            fixture=Path(d)/'fresh.blend'
            run('scripts/build.py','fresh-build.log',args=['--out',fixture])
            run('tests/native.py','fresh-test.log',fixture,marker='PASS 20/20')
            run('tests/native.py','native.log',DIST,marker='PASS 20/20')
            run('tests/engine_check.py','engine.log',args=['--stress'],marker='PASS stress')
            run('tests/pixel_check.py','pixels.log',marker='PASS vector fallback')
    elif a=='gui':
        run('tests/gui.py','gui.log',DIST,gui=True,marker='GUI PASS')
        run('tests/resume_gui.py','resume.log','tests/fixtures/gui-edit.blend',gui=True,marker='TIMING PASS')
    elif a=='gates':
        run('scripts/inspect_api.py','api.log')
        run('scripts/gates.py','gates.log',marker='G2 PASS')
        run('tests/gate_click.py','gate3.log',gui=True,marker='G3 PASS')
    elif a=='benchmark':
        run('tests/benchmark.py','benchmark.log')
    elif a=='preview':
        run('scripts/preview.py','preview.log',DIST)
    elif a=='capture':
        with tempfile.TemporaryDirectory() as temp:
            run('scripts/capture.py','capture.log',DIST,gui=True,args=[temp],marker='CAPTURE PASS')
            subprocess.run(['ffmpeg','-loglevel','error','-y','-f','concat','-safe','0','-i',str(Path(temp)/'shots.txt'),
                '-vf','fps=25,scale=1920:-2:flags=lanczos','-c:v','libx264','-crf','16','-pix_fmt','yuv420p',
                '-movflags','+faststart','dist/demo.mp4'],check=True)
if __name__=='__main__':main()
