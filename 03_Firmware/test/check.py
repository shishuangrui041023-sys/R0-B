# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Kenobi
"""Offline regression tests. Requires Python dependencies and Arm GNU. No target or login."""
import io,json,secrets,sys,tempfile,unittest
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import build,provision,flash,pyzipper
from cryptography.hazmat.primitives.asymmetric import ec

class Tests(unittest.TestCase):
    def test_passcode(self):
        alphabet = b'0123456789ABCDEFGHJKMNPQRSTVWXYZ'
        for ch in alphabet:
            code = bytes([ch])*12
            self.assertEqual(provision.validate_passcode(code),code)
        for bad in (b'',b'X'*11,b'X'*13,b'X'*10+b'\r\n'):
            with self.assertRaises(ValueError):
                provision.validate_passcode(bad)
        for ch in b'ILOUaz- _\xff':
            with self.assertRaises(ValueError):
                provision.package('Bench', [], b'X'*11+bytes([ch]))

    def test_prebuilt(self):
        with tempfile.TemporaryDirectory() as d:
            data=build.build('test','standalone',d)
            self.assertIn(b'R0-BLE-TEST',data)
            for ext in ('hex','bin'):
                ref=root/'prebuilt'/('test.'+ext)
                a=(Path(d)/ref.name).read_bytes()
                b=ref.read_bytes()
                self.assertEqual(a,b,'Reference uses Arm GNU 14.2.Rel1, compare toolchain versions.')
    def test_guardrails(self):
        data=(root/'prebuilt'/'test.bin').read_bytes()
        empty=b'\xff'*524288
        cfg=empty[:4096]
        page=flash.plan(empty,cfg,data,None,0)
        current=page+empty[4096:]
        self.assertEqual(flash.plan(current,cfg,data,data,0),page)
        for source,uicr,new,old,base in [
              (current,cfg,data,None,0),(empty,cfg,data,data,0),
              (empty,b'\0'*4096,data,None,0),(empty,cfg,data,None,0x27000),
              (empty,cfg,data+b'\0'*4096,None,0),(empty,cfg,data[4:],None,0),
              (empty[:-1]+b'\0',cfg,data,None,0),(empty[:4096],cfg,data,None,0)]:
            with self.assertRaises(ValueError):flash.plan(source,uicr,new,old,base)
    def test_android(self):
        with tempfile.TemporaryDirectory() as d:
            for model,n in [('k3',16),('k4',64)]:
                keys=provision.generate(n)
                pw=''.join(secrets.choice(provision.CODE_ALPHABET) for _ in range(12)).encode()
                blob=provision.package('Bench',keys,pw)
                with pyzipper.AESZipFile(io.BytesIO(blob)) as z:
                    z.setpassword(pw)
                    obj=json.loads(z.read(next(x for x in z.namelist() if x.endswith('.json'))))
                self.assertEqual(len(obj['private_keys']),n)
                frames=[]
                for key,value in zip(keys,obj['private_keys']):
                    k=ec.derive_private_key(int(value,16),ec.SECP224R1())
                    x=provision.pub(k)
                    self.assertEqual(x,provision.pub(key))
                    row=provision.packet(x)
                    self.assertEqual(row[0:2],b'\x42\x25')
                    self.assertEqual(row[8:15],bytes.fromhex('1e ff 4c 00 12 19 00'))
                    self.assertEqual(bytes([(row[7]&63)|(row[37]<<6)])+row[6:1:-1]+row[15:37],x)
                    frames.append(row)
                for mode in ('standalone','legacy'):
                    b=build.build(model,mode,d,frames)
                    self.assertIn(b''.join(frames),b)
                    for value in obj['private_keys']:self.assertNotIn(bytes.fromhex(value),b)
if __name__=='__main__':unittest.main()
