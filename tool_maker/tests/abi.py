import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from contract import EXAMPLES, validate

for p in EXAMPLES:
    assert validate(p)==p
    assert validate(dict(p,code=p['code'][:3]+['report']))
    for change in [dict(version=True),dict(code=['shell']*4),dict(tolerance_m=-1),
                   dict(tolerance_m=float('nan')),dict(units='feet'),dict(a='curve'),
                   dict(code=p['code']*2),dict(code=['tips']*4)]:
        try: validate(p|change)
        except ValueError: continue
        raise AssertionError(change)
print('ABI PASS')
