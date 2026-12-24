# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Kenobi
"""Offline board preparation. No account credentials, Internet or probe needed."""
import argparse,getpass,io,json,os,re,secrets,time
from pathlib import Path
import pyzipper,yaml
from cryptography.hazmat.primitives.asymmetric import ec
from build import build,root

# Canonical alphabet used by OpenTagViewer 1.2.0 (BundlePasscode.java).
# Reject ambiguous characters instead of silently changing a user's password.
CODE_ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'

def validate_passcode(pw):
    if not isinstance(pw, bytes) or len(pw) != 12 or any(c not in CODE_ALPHABET.encode('ascii') for c in pw):
        raise ValueError('Use 12 random digits or uppercase letters. Exclude I, L, O, U and separators.')
    return pw

def pub(key):
    return key.public_key().public_numbers().x.to_bytes(28,'big')

def packet(x):
    addr=bytes([x[0]|0xc0])+x[1:6]
    return bytes([66,37])+addr[::-1]+bytes.fromhex('1e ff 4c 00 12 19 00')+x[6:]+bytes([x[0]>>6,0])

def generate(count):
    used=set()
    keys=[]
    while len(keys)<count:
        k=ec.generate_private_key(ec.SECP224R1())
        x=pub(k)
        ad=packet(x)[2:8]
        if ad in used or (x[0]&63) in (0,63):continue
        keys.append(k);used.add(ad)
    return keys

def package(name,keys,pw):
    validate_passcode(pw)
    ident='tag-'+pub(keys[0])[:6].hex()
    member='CustomAccessories/'+ident+'.json'
    data=dict(type='custom_rolling_key_accessory',
              private_keys=[k.private_numbers().private_value.to_bytes(28,'big').hex() for k in keys],
              name=name,identifier=ident)
    meta=dict(version='0.0.3',exportTimestamp=int(time.time()*1000),sourceUser=name,via='R0-B local export')
    out=io.BytesIO()
    with pyzipper.AESZipFile(out,'w',compression=pyzipper.ZIP_DEFLATED,encryption=pyzipper.WZ_AES) as z:
        z.setpassword(pw)
        z.setencryption(pyzipper.WZ_AES,nbits=256)
        z.writestr(member,json.dumps(data,separators=(',',':')).encode())
        z.writestr('OPENTAGVIEWER.yml',yaml.safe_dump(meta).encode())
    blob=out.getvalue()
    with pyzipper.AESZipFile(io.BytesIO(blob)) as z:
        z.setpassword(pw)
        if len(z.namelist())!=2 or any(not info.flag_bits&1 or info.wz_aes_strength!=3 for info in z.infolist()):
            raise ValueError('encryption failed')
        if json.loads(z.read(member))!=data or yaml.safe_load(z.read('OPENTAGVIEWER.yml'))!=meta:
            raise ValueError('archive check failed')
    return blob

def make(model,name,mode,pw):
    if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,23}',name):raise ValueError('Use 1-24 ASCII letters/digits/-/_')
    validate_passcode(pw)
    out=root/'private'/name
    if out.exists():raise SystemExit('Device name exists. Do not overwrite existing devices.')
    keys=generate({'k3':16,'k4':64}[model])
    frames=list(map(lambda k:packet(pub(k)),keys))
    blob=package(name,keys,pw)
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    image=build(model,mode,out,frames)
    if any(k.private_numbers().private_value.to_bytes(28,'big') in image for k in keys):
        raise ValueError('unsafe image')
    with (out/(name+'-OpenTagViewer.zip')).open('xb') as f:f.write(blob)
    print('Verified:',len(keys),'slots. Keep the entire private directory offline.')
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=['k3','k4'])
    p.add_argument('name')
    p.add_argument('--mode',choices=['standalone','legacy'],default='standalone')
    args=p.parse_args()
    import sys
    if not sys.stdin.isatty():raise SystemExit('Interactive console required.')
    pw=getpass.getpass('12 random digits or uppercase letters, excluding I/L/O/U (hidden): ')
    try:
        code=validate_passcode(pw.encode('ascii'))
    except (UnicodeError, ValueError):
        raise SystemExit('Use 12 characters from '+CODE_ALPHABET+'. Nothing written.')
    if pw!=getpass.getpass('Repeat import code (hidden): '):raise SystemExit('Mismatch. Nothing written.')
    make(args.model,args.name,args.mode,code)
