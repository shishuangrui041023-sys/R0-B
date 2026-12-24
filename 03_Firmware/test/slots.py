# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Kenobi
"""Emulate only the ARM slot selectors. No account, probe or per-device keys."""
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build


def check_slots(mode, address, model, count, period, selector):
    # Use distinctive dummy rows. This is a RAM copy test, not a radio test.
    frames = [bytes([i+1]) * 39 for i in range(count)]
    with tempfile.TemporaryDirectory() as out:
        program = build.build(model, mode, out, frames)
        names = subprocess.check_output(
            [build.tool('nm'), '-n', str(Path(out) / (model + '.elf'))], text=True
        )
    symbols = {p[2]: int(p[0], 16) for line in names.splitlines()
               if len(p := line.split()) == 3}
    cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    cpu.mem_map(address, 4096)
    cpu.mem_write(address, program)
    cpu.mem_map(0x20000000, 65536)
    cpu.reg_write(UC_ARM_REG_SP, 0x20010000)
    stop = address + 4092
    previous = 0xffffffff
    times = {0, 1, 2, 0xffffffff}
    for edge in range(1, 3 * count + 1):
        times.update(edge * period + delta for delta in range(-2, 3))
    # The last input simulates a clean boot into slot zero.
    for i, elapsed in enumerate(sorted(times) + [0]):
        if i == len(times):
            previous = 0xffffffff
            cpu.mem_write(symbols['packet'], bytes(39))
        cpu.reg_write(UC_ARM_REG_R0, elapsed)
        cpu.reg_write(UC_ARM_REG_R1, previous)
        cpu.reg_write(UC_ARM_REG_LR, stop | 1)
        cpu.emu_start(symbols[selector] | 1, stop, count=500)
        selected = cpu.reg_read(UC_ARM_REG_R0)
        expected = elapsed // period % count
        if (cpu.reg_read(UC_ARM_REG_PC) != stop or selected != expected or
                bytes(cpu.mem_read(symbols['packet'], 39)) != frames[expected]):
            raise RuntimeError(f'{mode} {model}: failed at {elapsed}s')
        previous = selected
    print(f'{mode} {model}: {len(times)+1} selector cases passed')
    return len(times) + 1


if __name__ == '__main__':
    total = 0
    for mode, address in [('standalone', 0), ('legacy', 0x27000)]:
        total += check_slots(mode, address, 'k3', 16, 3600, 'select_hourly_packet')
        total += check_slots(mode, address, 'k4', 64, 900, 'select_quarter_hour_packet')
    print(f'Passed {total} ARM selector cases')
