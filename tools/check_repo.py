# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Kenobi
"""Offline cross-checks for the four-pad R0-B export. Python 3.12, standard library only."""
import csv
import hashlib
import json
from pathlib import Path
import re
from statistics import median
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows(name):
    with (ROOT/name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def bom(path, part, qty):
    found = []
    for line in rows('02_BOM/' + path):
        if line[part] == '另购':
            continue
        refs = [r.strip() for r in line[part].split(',')]
        require(len(refs) == int(line[qty]), f'{path}: quantity at {refs}')
        found.extend(refs)
    require(len(found) == len(set(found)) == 19, f'{path}: expected 19 unique parts')
    return set(found)


def hardware():
    parts = bom('BOM_EDA.csv', 'Designator', 'Quantity')
    require(parts == bom('BOM_purchase.csv', '位号', '单板用量'), 'Purchase BOM mismatch')
    cpl = rows('02_BOM/CPL_EDA_mm.csv')
    require(len(cpl) == 19 and {r['Designator'] for r in cpl} == parts, 'CPL mismatch')
    with ZipFile(ROOT/'02_BOM/R0-B_BOM.xlsx') as z:
        require(z.testzip() is None, 'Invalid Excel file')
    with ZipFile(ROOT/'01_Hardware/R0-B.epro2') as z:
        require(z.testzip() is None, 'Invalid EDA archive')
        raw = b'\n'.join(z.read(s) for s in z.namelist() if s.endswith('.epru'))
        pads = {p.decode() for p in re.findall(rb'"(TP\d+)"', raw)}
        require(pads == {'TP1','TP2','TP3','TP4'}, 'Check the schematic test points')
    with ZipFile(ROOT/'01_Hardware/Gerber_R0-B.zip') as z:
        require(z.testzip() is None and len(z.namelist()) == 14, 'Check Gerber archive')
        for ext in ('.GTL', '.GBL', '.GKO', '.DRL', '.GTS', '.GBS'):
            require(any(n.endswith(ext) for n in z.namelist()), f'Missing {ext}')
        probe = json.loads(z.read('FlyingProbeTesting.json'))
    require(probe['lengthUnit'] == 'mil', 'Unexpected units')
    def records(key):
        group = probe[key]
        return [dict(zip(group['fields'], r, strict=True)) for r in group['rows']]
    mounted = {r['COMPONENT_NAME']: r for r in records('components')
               if not re.fullmatch(r'PAD\d+', r['COMPONENT_NAME'])}
    require(set(mounted) == parts, 'Flying probe parts mismatch')
    for r in cpl:
        ref = r['Designator']
        m = mounted[ref]
        require(m['LAYER'] == r['Layer'] == ('B' if ref == 'BT1' else 'T'), ref+' layer')
        for axis in 'XY':
            val = float(r['Mid '+axis].removesuffix('mm'))
            require(abs(val - m[axis+'_COORDINATE'] * 0.0254) < 0.002, ref+' '+axis)
        require((m['ANGLE'] - float(r['Rotation'])) % 360 == 0, ref+' angle')
    pts = sorted((r['PIN_X'], r['PIN_NAME'].split('_')[-1], r['NET_NAME'])
                 for r in records('pins') if re.search(r'_TP\d+$',r['PIN_NAME']))
    require([(name, net) for _, name, net in pts] ==
            [('TP1','VBAT'), ('TP2','SWDIO'), ('TP3','SWDCLK'), ('TP4','GND')],
            'Check left-to-right SWD pad order')
    nets = {p['PIN_NAME']:p['NET_NAME'] for p in records('pins')}
    for pin, net in {'U1_25':'SWDCLK', 'U1_26':'SWDIO', 'BT1_1':'VBAT',
                     'BT1_2':'GND', 'BT1_3':'VBAT'}.items():
        require(nets.get(pin) == net, f'Check {pin}')
    print('OK: EDA, Gerber, two BOMs, 19 placements, SWD and battery nets')


def docs():
    files = [ROOT/'README.md', ROOT/'LICENSE.md', ROOT/'CONTRIBUTING.md', ROOT/'SECURITY.md']
    for sub in ('02_BOM', '04_Docs', '.github'):
        files.extend((ROOT/sub).rglob('*.md'))
    for f in files:
        data = f.read_text(encoding='utf-8')
        for ref in re.findall(r'\]\(([^)]+)\)|(?:href|src)="([^"]+)"', data):
            link = (ref[0] or ref[1]).split('#',1)[0]
            if not link or link.startswith('https://'):
                continue
            target = (f.parent / link).resolve()
            require(target.is_relative_to(ROOT) and target.is_file(), f'{f.name}: {link}')
            for part in target.relative_to(ROOT).parts[::-1]:
                require(part in {x.name for x in target.parent.iterdir()}, f'Case mismatch: {link}')
                target = target.parent
    data = rows('04_Docs/ble-sample.csv')
    require(len(data) == 37 and list(data[0]) == ['elapsed_s','rssi_dBm'], 'Sample columns')
    pairs = [(float(r['elapsed_s']), int(r['rssi_dBm'])) for r in data]
    require(pairs == sorted(pairs) and median(s for _,s in pairs) == -48, 'RSSI sample')
    summary = []
    for start in range(0, 900, 180):
        values = [s for t,s in pairs if start <= t < start+180]
        summary.append((len(values), median(values), min(values), max(values)))
    require(summary == [(7,-45,-49,-42),(10,-36.5,-49,-31),(8,-48,-55,-41),
                        (6,-50.5,-53,-48),(6,-50.5,-54,-47)], 'Sample groups')
    print(f'OK: links in {len(files)} documents and 37 anonymous BLE samples')


def verify_files():
    manifest = ROOT/'SHA256SUMS.txt'
    if not manifest.is_file():
        return
    n = 0
    for line in manifest.read_text(encoding='utf-8').splitlines():
        expected, path = line.split('  ', 1)
        f = (ROOT/path).resolve()
        require(f.is_relative_to(ROOT) and f.is_file(), 'Missing release file: '+path)
        require(hashlib.sha256(f.read_bytes()).hexdigest() == expected, 'Changed file: '+path)
        n += 1
    require(n > 0, 'Empty release manifest')
    print(f'OK: {n} SHA-256 checks')


if __name__ == '__main__':
    hardware()
    docs()
    verify_files()
