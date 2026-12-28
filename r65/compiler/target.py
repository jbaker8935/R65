# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""
Compilation target: SNES cartridge vs Wildbits K2 (F256 / Core2x).

SNES defaults match the historical constants in codegen/constants.py so
existing output stays byte-identical. K2 uses the memory contract in
docs/k2-target.md.
"""
from dataclasses import dataclass, field
from typing import Optional, Tuple

from r65.compiler.codegen.constants import (
    DEFAULT_STACK_LOWER, DEFAULT_STACK_UPPER,
    LOWRAM_END, LOWRAM_START,
    RAM_END, RAM_START,
    WRAM_BANK, WRAM_BANK2, WRAM_BANK2_START, WRAM_BANK_START,
    ZEROPAGE_END, ZEROPAGE_START,
)


@dataclass(frozen=True)
class TargetDesc:
    """Per-platform memory map, packaging, and codegen switches."""
    name: str
    zeropage_start: int
    zeropage_end: int
    lowram_start: int
    lowram_end: int
    lowram_auto_start: int
    ram_start: int
    ram_end: int
    default_stack_lower: int
    default_stack_upper: int
    # Bytes the allocator must never hand out (MMU regs, library DP, ...).
    reserved_dp: Tuple[Tuple[int, int], ...] = ()
    emit_snes_header: bool = True
    emit_vectors: bool = True
    emit_entry_setup: bool = True
    allow_snesrom: bool = True
    allow_banks: bool = True
    allow_interrupt: bool = True
    rom_base: int = 0x00
    # WLA slot used for #[ram] .RAMSECTION (SNES slot 1 = $7E2000).
    ram_slot: int = 1
    ram_bank_base: int = WRAM_BANK_START
    ram_bank2_base: int = WRAM_BANK2_START
    extra_link_objs: Tuple[str, ...] = ()
    # First address handed to auto `#[ram]` (defaults to ram_start). Explicit
    # `#[ram(addr)]` may still land anywhere in ram_start..ram_end.
    auto_ram_start: Optional[int] = None

    def bank_of(self, addr: int) -> int:
        """Bank byte for MVN / long addressing.

        SNES keeps the historical split: WRAM $7E/$7F, everything below
        $7E0000 is bank 0 (low RAM and mirrors). K2 uses the 24-bit high byte.
        """
        if self.name == 'snes':
            if addr >= WRAM_BANK2_START:
                return WRAM_BANK2
            if addr >= WRAM_BANK_START:
                return WRAM_BANK
            return 0x00
        return (addr >> 16) & 0xFF

    def is_wram(self, addr: int) -> bool:
        """True if *addr* is in the target's far RAM (needs long addressing)."""
        return self.ram_start <= addr <= self.ram_end

    def lowram_offset(self, address: int):
        """Low-RAM offset *address* reaches, or None."""
        bank, offset = address >> 16, address & 0xFFFF
        if offset > self.lowram_end:
            return None
        if self.name == 'snes':
            if bank & 0x7F <= 0x3F or bank == 0x7E:
                return offset
            return None
        if bank == 0:
            return offset
        return None


SNES_TARGET = TargetDesc(
    name='snes',
    zeropage_start=ZEROPAGE_START,
    zeropage_end=ZEROPAGE_END,
    lowram_start=LOWRAM_START,
    lowram_end=LOWRAM_END,
    lowram_auto_start=ZEROPAGE_END + 1,
    ram_start=RAM_START,
    ram_end=RAM_END,
    default_stack_lower=DEFAULT_STACK_LOWER,
    default_stack_upper=DEFAULT_STACK_UPPER,
)

K2_TARGET = TargetDesc(
    name='k2',
    zeropage_start=0x10,
    zeropage_end=0xDF,
    lowram_start=0x0000,
    lowram_end=0x1FFF,
    lowram_auto_start=0x0200,
    ram_start=0x020000,
    ram_end=0x1FFFFF,
    auto_ram_start=0x080000,
    default_stack_lower=0x1000,
    default_stack_upper=0x1FFF,
    reserved_dp=((0x00, 0x0F), (0xE0, 0xFF)),
    emit_snes_header=False,
    emit_vectors=False,
    emit_entry_setup=False,
    allow_snesrom=False,
    allow_banks=True,
    allow_interrupt=False,
    rom_base=0x00,
    ram_slot=3,
    ram_bank_base=0x020000,
    ram_bank2_base=0x030000,
)

TARGETS = {
    'snes': SNES_TARGET,
    'k2': K2_TARGET,
}


def get_target(name: Optional[str] = None) -> TargetDesc:
    """Resolve `--target` (default snes). Unknown names raise ValueError."""
    key = (name or 'snes').lower()
    if key not in TARGETS:
        raise ValueError(
            f"unknown target {name!r}; choose one of: {', '.join(sorted(TARGETS))}"
        )
    return TARGETS[key]
