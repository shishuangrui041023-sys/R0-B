# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Kenobi
"""nRF52832 QFAA. Probe and back up by default. No unlock, mass erase or UICR writes."""
import argparse,datetime,os,shutil,struct,subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
checks={0x10000100:0x52832,0x1000010c:64,0x10000110:512,0x10000010:4096,0x10000014:128}

def image_at(data,base):
    if not 256<len(data)<=4096:raise ValueError('Expected one page of raw BIN, not HEX.')
    sp,pc=struct.unpack_from('<II',data)
    if sp!=0x20010000 or not (pc&1 and base+256<=pc<base+len(data)):
        raise ValueError('Unexpected vector table. Check model and link address.')
    return data.ljust(4096,b'\xff')

def plan(old,uicr,app,prev,base):
    if len(old)!=524288 or len(uicr)!=4096 or base not in (0,0x27000):
        raise ValueError('Invalid backup or address.')
    result=image_at(app,base)
    blank=b'\xff'*4096
    if base==0:
        if old[4096:]!=blank*127 or uicr!=blank:
            raise ValueError('Nonblank Flash outside application or UICR in use. Stop for inspection.')
    elif prev is None or old[:4096]==blank:
        raise ValueError('Legacy requires verified existing boot chain and previous image.')
    expected=blank if prev is None else image_at(prev,base)
    if old[base:base+4096]!=expected:
        raise ValueError('Page not blank or mismatched --previous BIN. Nothing written.')
    return result

def run(d,exe,probe,ops):
    path=Path(exe).resolve()
    args=[str(path)]
    script=path.parent.parent/'openocd'/'scripts'
    if script.is_dir():args+=['-s',str(script)]
    args+=['-c','gdb port disabled; tcl port disabled; telnet port disabled',
           '-f','interface/'+probe+'.cfg','-c','transport select swd','-f','target/nordic/nrf52.cfg',
           '-c','adapter speed 100; reset_config none']
    body=['init']+['if {[lindex [read_memory 0x%x 32 1] 0] != %d} {error "Unexpected chip"}'%(a,v)
                   for a,v in checks.items()]+['halt 3000']+ops
    cmd='if {[catch {\n'+'\n'.join(body)+'\n} msg]} {echo $msg; catch {resume}; shutdown error} else {shutdown}'
    subprocess.run([*args,'-c',cmd],cwd=d,check=True,timeout=150)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--probe',choices=['cmsis-dap','stlink'],default='cmsis-dap')
    p.add_argument('--openocd',default=os.getenv('OPENOCD') or shutil.which('openocd'))
    p.add_argument('--write',type=Path,help='Raw .bin. Omitting this only backs up.')
    p.add_argument('--previous',type=Path,help='Exact old raw .bin for a verified update.')
    p.add_argument('--legacy',action='store_true',help='Only for a known handoff at 0x27000.')
    a=p.parse_args()
    if not a.openocd:p.error('Set OPENOCD or add openocd to PATH.')
    base=0x27000 if a.legacy else 0
    if not a.write and (a.previous or a.legacy):p.error('Use --previous/--legacy with --write.')
    if a.legacy and not a.previous:p.error('Legacy update requires --previous.')
    if a.write:
        app=a.write.read_bytes()
        image_at(app,base)
        prev=a.previous.read_bytes() if a.previous else None
    backups=root/'backups'
    backups.mkdir(exist_ok=True)
    d=Path(tempfile.mkdtemp(prefix=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-'),dir=backups))
    print('Keep backup private:',d,flush=True)
    run(d,a.openocd,a.probe,['dump_image before.bin 0 0x80000','dump_image uicr.bin 0x10001000 0x1000',
                             'dump_image chip.bin 0x10000060 8','resume'])
    old=(d/'before.bin').read_bytes()
    uicr=(d/'uicr.bin').read_bytes()
    if (len(old),len(uicr),(d/'chip.bin').stat().st_size)!=(524288,4096,8):
        raise RuntimeError('Short read. Stop.')
    if not a.write:
        print('Backup complete. No write requested.')
        return
    page=plan(old,uicr,app,prev,base)
    (d/'page.bin').write_bytes(page)
    expected=old[:base]+page+old[base+4096:]
    (d/'expected.bin').write_bytes(expected)
    run(d,a.openocd,a.probe,['verify_image chip.bin 0x10000060 bin','verify_image before.bin 0 bin',
        'verify_image uicr.bin 0x10001000 bin',f'flash write_image erase page.bin {base:#x} bin',
        'verify_image expected.bin 0 bin','verify_image uicr.bin 0x10001000 bin','reset run'])
    print('Flash and UICR verified.')
if __name__=='__main__':main()
