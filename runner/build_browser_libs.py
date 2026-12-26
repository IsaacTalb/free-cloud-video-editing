"""Package the observed missing Chromium dependencies from Ubuntu noble apt."""
import argparse
import json
import platform
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path
from studio.browser_libs import ARCHIVE, MANIFEST, PACKAGES, REQUIRED
from studio.runtime_pack import sha256_file, wrap_archive


def build(output):
    info=platform.freedesktop_os_release()
    if info.get('ID')!='ubuntu' or info.get('VERSION_ID')!='24.04' or platform.machine()!='x86_64':
        raise RuntimeError('Build on Ubuntu 24.04 x86_64 only.')
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='studio-libs-build-') as tmp:
        root=Path(tmp);debs=root/'debs';debs.mkdir();payload=root/'payload';payload.mkdir();lib=payload/'lib';lib.mkdir();licenses=payload/'licenses';licenses.mkdir()
        subprocess.run(['apt-get','download',*PACKAGES],cwd=debs,check=True,timeout=120)
        unpacked=root/'unpacked';unpacked.mkdir();seen=set()
        for deb in sorted(debs.glob('*.deb')):
            name=subprocess.check_output(['dpkg-deb','-f',str(deb),'Package'],text=True).strip()
            if name not in PACKAGES:raise RuntimeError('Unexpected Ubuntu package.')
            seen.add(name);subprocess.run(['dpkg-deb','-x',str(deb),str(unpacked)],check=True)
        if seen!=set(PACKAGES):raise RuntimeError('Missing Ubuntu dependency packages.')
        source=unpacked/'usr/lib/x86_64-linux-gnu'
        for file in source.glob('*.so*'):
            if file.is_symlink():
                target=file.readlink()
                if target.is_absolute() or len(target.parts)!=1:raise RuntimeError('Unsafe shared library link.')
                (lib/file.name).symlink_to(target)
            elif file.is_file():shutil.copy2(file,lib/file.name)
        for name in PACKAGES:
            doc=unpacked/'usr/share/doc'/name/'copyright'
            if not doc.is_file():raise RuntimeError('Package copyright notice missing.')
            shutil.copy2(doc,licenses/(name+'.copyright'))
        if not all((lib/name).is_file() for name in REQUIRED):raise RuntimeError('Missing required browser libraries.')
        (payload/'browser-libs.json').write_text(json.dumps(MANIFEST))
        archive=root/ARCHIVE
        with tarfile.open(archive,'w:gz') as tf:
            for name in ('browser-libs.json','lib','licenses'):tf.add(payload/name,arcname=name)
        (root/(ARCHIVE+'.sha256')).write_text(sha256_file(archive)+'\n')
        wrapped=wrap_archive(archive,output)
        print('Browser library data pack:',wrapped.stat().st_size,'bytes')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);build(p.parse_args().output)
