/* Copyright (c) 2026 Kenobi. SPDX-License-Identifier: MIT */
ENTRY(startup)
MEMORY
{
    APP (rx) : ORIGIN = 0x00000000, LENGTH = 4096
    RAM (rw) : ORIGIN = 0x20008100, LENGTH = 0x3000
}
SECTIONS {
    .vectors : { KEEP(*(.vectors)) } > APP
    .text : { *(.text*) *(.rodata*) . = ALIGN(4); } > APP
    .data : { *(.data*) } > RAM
    ASSERT(SIZEOF(.data) == 0, "No initialized RAM allowed")
    .bss (NOLOAD) : { . = ALIGN(4); _bss_start = .; *(.bss*) *(COMMON) . = ALIGN(4); _bss_end = .; } > RAM
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) *(.ARM.attributes*) }
}
