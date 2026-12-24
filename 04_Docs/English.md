# R0-B · A coin-cell BLE tag for personal belongings

[中文首页](../README.md) · [Schematic](../01_Hardware/Schematic.png) · [Board source](../01_Hardware/R0-B.epro2) · [Gerbers](../01_Hardware/Gerber_R0-B.zip) · [BOM](../02_BOM/R0-B_BOM.xlsx)

I'm Kenobi, a student who wanted a small tag for my backpack. R0-B combines an nRF52832-QFAA, a 32 MHz crystal, a ceramic antenna and a CR2032 holder on a two-layer board. The bare PCB measures approximately 25.53 × 18.03 mm. Allow extra clearance for the cell.

**Prototype status.** The [retouched photo](images/R0-B-photo.jpg) and [37 local BLE samples](ble-sample.csv) come from an earlier five-pad board. The current design has four pads. The trace between L1 and C11 went from 9.73 mm to 1.38 mm. RF performance, power consumption and standalone startup still need bench validation on the revised board.

## First build

1. Check the [placement file](../02_BOM/CPL_EDA_mm.csv), especially the bottom-side battery holder, antenna orientation and C3 value. The board has 19 component placements plus a separately purchased cell.
2. Use Python 3.12 and Arm GNU Toolchain 14.2.Rel1. Run the following from the repository root. These commands leave the hardware untouched.

```powershell
python tools/check_repo.py
cd 03_Firmware
python build.py
Get-FileHash .\build\standalone\test\test.bin
Get-FileHash .\prebuilt\test.bin
```

3. Follow the [four-pad wiring drawing](../01_Hardware/SWD.png) and the [assembly and flashing guide in Chinese](装配与烧录.md). With the cell removed, use one regulated 3.0 V supply and a common ground. Never put 5 V on VBAT. Use a supported SWD probe with OpenOCD. Run the backup step first.
4. Start on a blank nRF52832-QFAA with the generic standalone image linked at address zero. Look for **R0-BLE-TEST** in a BLE scanner. The legacy image requires a compatible existing boot chain.

K3 and K4 are optional experiments with rotating identifiers. They repeat after 16 hours and restart from slot zero on power-up. Local BLE reception alone cannot establish a new network location report. This project has no GNSS, cellular modem, UWB or official Find My accessory certification. Real-time updates are not guaranteed.

Use the board only for your own items or with explicit consent. Keep device bundles, passcodes, backups and location history offline and out of Git. See [contribution notes](../CONTRIBUTING.md) and [license details](../LICENSE.md). Original hardware and documentation use CC BY-SA 4.0. Original software uses MIT. Vendor headers retain their own terms.
