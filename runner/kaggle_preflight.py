"""One explicitly approved private CPU notebook to diagnose runtime setup."""
import base64
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from runner.bridge import build_studio_bundle
from studio.runtime_probe import LIB

RESULTS={'ok','failed','not_run','missing_libraries','missing_executable','abi_mismatch','permission','webgl_unavailable','timeout','browser_crash','unknown'}


def safe_report(report):
    out={}
    for key in ('os_id','os_version','python','glibc'):
        value=report.get(key,'unknown')
        out[key]=value if isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,30}',value) else 'unknown'
    for key in ('browser_pack','browser','voice_pack','voice'):
        value=report.get(key);out[key]=value if isinstance(value,str) and value in RESULTS else 'unknown'
    libs=report.get('missing_libraries',[])
    out['missing_libraries']=[x for x in libs[:30] if isinstance(x,str) and LIB.fullmatch(x)] if isinstance(libs,list) else []
    return out


def make_probe(folder,owner,browser,voice):
    if not re.fullmatch(r'[A-Za-z0-9_-]+',owner) or any(not re.fullmatch(r'[A-Za-z0-9_-]+/[A-Za-z0-9_-]+',x) for x in (browser,voice)):
        raise ValueError('Invalid private dataset configuration')
    bundle=build_studio_bundle()
    slug='cloud-video-runtime-diagnostic'
    code=f'''import base64, hashlib, io, json, sys, tarfile, tempfile
from pathlib import Path
ROOT=Path(tempfile.mkdtemp(prefix='studio-probe-'))
raw=base64.b64decode({bundle['b64']!r})
assert hashlib.sha256(raw).hexdigest()=={bundle['sha256']!r}
with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as tf:
    tf.extractall(ROOT,filter='data')
sys.path.insert(0,str(ROOT))
from studio.runtime_probe import inspect
report=inspect({browser!r},{voice!r})
Path('/kaggle/working/probe.json').write_text(json.dumps(report))
print('Runtime probe complete')
'''
    if len(code.encode())>1_000_000:raise ValueError('Probe notebook exceeds transfer limit')
    (folder/'probe.py').write_text(code)
    meta={'id':owner+'/'+slug,'title':'Cloud Video Runtime Diagnostic','code_file':'probe.py','language':'python','kernel_type':'script','is_private':True,'enable_gpu':False,'enable_internet':False,'dataset_sources':[browser,voice],'competition_sources':[],'kernel_sources':[]}
    (folder/'kernel-metadata.json').write_text(json.dumps(meta))
    return meta['id']


def run():
    from kaggle.api.kaggle_api_extended import KaggleApi
    owner=os.environ['KAGGLE_OWNER'];browser=os.environ['KAGGLE_RUNTIME_DATASET'];voice=os.environ['KAGGLE_KITTEN_DATASET']
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)/'kernel';folder.mkdir();out=Path(tmp)/'out';out.mkdir()
        kernel=make_probe(folder,owner,browser,voice)
        api=KaggleApi();api.authenticate()
        result=api.kernels_push(str(folder),timeout='600')
        if result is None or result.error:raise RuntimeError('Private probe rejected')
        # Kaggle generates the new notebook slug from its title. Confirm the
        # returned URL before polling rather than guessing or resubmitting.
        url=str(getattr(result,'url','') or '')
        if url and url not in ('https://www.kaggle.com/code/'+kernel,'https://www.kaggle.com/'+kernel):
            raise RuntimeError('Kaggle returned an unexpected private notebook URL')
        deadline=time.monotonic()+8*60
        while time.monotonic()<deadline:
            state=str(api.kernels_status(kernel).status).lower().split('.')[-1]
            if state in ('complete','completed'):break
            if state in ('error','failed','cancelled','canceled','cancel_acknowledged'):raise RuntimeError('Private probe failed')
            time.sleep(15)
        else:raise RuntimeError('Private probe timed out')
        api.kernels_output(kernel,str(out),file_pattern=r'^probe\.json$',force=False,quiet=True)
        return safe_report(json.loads((out/'probe.json').read_text()))


if __name__=='__main__':
    try:
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            report=run()
        print('PRIVATE_RUNTIME_PROBE',json.dumps(report))
    except Exception:
        print('Private runtime probe failed; inspect private notebook.',file=sys.stderr);sys.exit(1)
