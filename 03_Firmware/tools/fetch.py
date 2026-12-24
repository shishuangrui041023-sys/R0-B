# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Kenobi
"""Fetch pinned official Windows x64 tools or Android app. Does not install or run them."""
import argparse,hashlib,urllib.request
from pathlib import Path
assets={
'openocd':('https://github.com/xpack-dev-tools/openocd-xpack/releases/download/v0.12.0-7/xpack-openocd-0.12.0-7-win32-x64.zip',
           '6bfd3c97135aafef8affc9af1acf34fd0e2b9ca26044506f6abd7f95b7630052'),
'arm':('https://developer.arm.com/-/media/Files/downloads/gnu/14.2.rel1/binrel/arm-gnu-toolchain-14.2.rel1-mingw-w64-i686-arm-none-eabi.zip',
       '6facb152ce431ba9a4517e939ea46f057380f8f1e56b62e8712b3f3b87d994e1'),
'android':('https://github.com/wanderdev0/OpenTagViewer/releases/download/android-app-v1.2.0/OpenTagViewer-1.2.0.apk',
           'e18a1c202b10bf7c9540341bf61f63dbf09f5b3e687de50603f2cbd96f50852a')}
def fetch(name):
    url,expected=assets[name]
    path=Path(__file__).resolve().parent/'downloads'/url.split('/')[-1]
    path.parent.mkdir(exist_ok=True)
    dest=path if path.exists() else path.with_suffix(path.suffix+'.partial')
    if dest!=path:
        with urllib.request.urlopen(url,timeout=90) as response, dest.open('wb') as f:
            for part in iter(lambda:response.read(1<<20),b''):f.write(part)
    with dest.open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest!=expected:raise SystemExit('Unexpected SHA-256. Do not open '+str(dest))
    if dest!=path:dest.rename(path)
    print('Verified',path)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('asset',nargs='+',choices=sorted(assets))
    for name in p.parse_args().asset:fetch(name)
