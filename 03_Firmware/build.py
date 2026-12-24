# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Kenobi
"""Build for a blank QFAA, or for a previously verified application handoff."""
import argparse, hashlib, os, shutil, struct, subprocess, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
def tool(name):
    exe='arm-none-eabi-'+name+('.exe' if os.name=='nt' else '')
    paths=[Path(os.environ.get('ARM_GNU_BIN','__unset__'))/exe,root/'tools'/'arm'/'bin'/exe,
           Path('C:/Program Files (x86)/Arm GNU Toolchain arm-none-eabi/14.2 rel1/bin')/exe]
    for t in paths:
        if t.is_file():return str(t.resolve())
    if shutil.which(exe):return shutil.which(exe)
    raise SystemExit('Install Arm GNU 14.2.Rel1 or set ARM_GNU_BIN.')
def build(model,mode='standalone',out=None,frames=None):
    if model not in ('test','k3','k4') or mode not in ('standalone','legacy'):
        raise ValueError('bad target')
    addr=0 if mode=='standalone' else 0x27000
    out=Path(out or root/'build'/mode/model).resolve()
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='r0build-') as tmp:
        d=Path(tmp)
        if model!='test':
            if not frames or len(frames)!={'k3':16,'k4':64}[model] or not all(len(v)==39 for v in frames):
                raise ValueError('Generate a fresh per-device set first.')
            (d/'loc_payload.h').write_text('static const uint8_t tag_packet[%d][39]={\n'%len(frames)+
                ',\n'.join('{'+','.join(str(i) for i in row)+'}' for row in frames)+'\n};\n',encoding='ascii')
        # Use a clean directory so an old loc_payload.h never overrides the selected board.
        shutil.copyfile(root/'src'/(model+'.c'),d/'app.c')
        args=['-mcpu=cortex-m4','-mthumb','-mfloat-abi=soft','-DNRF52832_XXAA','-std=gnu11',
              '-Os','-ffreestanding','-fno-builtin','-fdata-sections','-ffunction-sections',
              '-Wall','-Wextra','-Werror','-nostdlib','-isystem',str(root/'include'),
              '-T',str(root/'src'/(mode+'.ld')),'-Wl,--gc-sections','-o','app.elf','app.c']
        subprocess.run([tool('gcc'),*args],cwd=d,check=True)
        for ext,fmt in [('bin','binary'),('hex','ihex')]:
            subprocess.run([tool('objcopy'),'-O',fmt,'app.elf','app.'+ext],cwd=d,check=True)
        image=(d/'app.bin').read_bytes()
        sp,pc=struct.unpack_from('<II',image)
        if sp!=0x20010000 or not (pc&1 and addr+256<=pc<addr+len(image)<=addr+4096):
            raise ValueError('invalid vector or image size')
        if frames and image.count(b''.join(frames))!=1:raise ValueError('packet table mismatch')
        for ext in ['bin','elf','hex']:shutil.copyfile(d/('app.'+ext),out/(model+'.'+ext))
        print(model,mode,hex(addr),len(image),'bytes',hashlib.sha256(image).hexdigest())
        return image
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--mode',choices=['standalone','legacy'],default='standalone')
    build('test',p.parse_args().mode)
