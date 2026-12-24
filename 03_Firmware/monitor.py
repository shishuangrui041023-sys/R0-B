# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Kenobi
"""Passive observation of advertisements without pairing. Use one bench board at a time."""
import asyncio,sys,time
from bleak import BleakScanner

async def monitor(duration):
    seen={}
    start=time.monotonic()
    def event(device,ad):
        if ad.local_name!='R0-BLE-TEST':return
        m=ad.manufacturer_data.get(65535,b'')
        if len(m)!=11 or m[:2]!=b'R0':return
        boot=int.from_bytes(m[2:6],'little')
        up=int.from_bytes(m[6:10],'little')
        key=(device.address,boot)
        if key in seen and seen[key][0]==up:return
        _,index,count=seen.get(key,(-1,len(seen)+1,0))
        seen[key]=(up,index,count+1)
        print(f'{time.monotonic()-start:6.1f}s   启动组 {index}   已运行 {up:6d}s   {ad.rssi:4d} dBm   复位标志 0x{m[10]:02X}',flush=True)
    async with BleakScanner(event):await asyncio.sleep(duration)
    if not seen or max(v[2] for v in seen.values())<2:
        print('样本不足，请检查扫描权限、供电和测试固件。')
        return 2
    print('启动组数',len(seen),'。若只有一块测试板，多组可能是中途重启。漏扫不等于复位。')
    return int(len(seen)>1)
if __name__=='__main__':
    sec=int(sys.argv[1]) if len(sys.argv)>1 else 180
    if sec<1:raise SystemExit('秒数必须为正整数')
    sys.exit(asyncio.run(monitor(sec)))
