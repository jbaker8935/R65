# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""Far pointer +/- must ADC/SBC #0 into the bank byte, not copy it."""

import re

from r65.compiler.main import compile_string

SRC = """
#[zeropage(0x10)] static mut P: far *u8;
#[zeropage(0x13)] static mut Q: far *u8;
#[zeropage(0x16)] static mut N: u16;
#[used] fn probe() {{ {body} }}
#[entry] fn main() -> ! {{ probe(); loop {{}} }}
"""


def _probe(body: str):
    asm = compile_string(SRC.format(body=body), cfg_options=["snes"])
    fn = re.split(r"\n\s+RT[SL]\b", asm.split("\nprobe:", 1)[1], 1)[0]
    return [line.split(";")[0].strip() for line in fn.splitlines()
            if line.strip() and not line.strip().startswith((".", ";"))]


def _has_bank_carry(code: list[str], op: str) -> None:
    """After the 16-bit add/sub, bank byte is loaded then ADC/SBC #0."""
    text = "\n".join(code)
    assert "ADC #$00" in text or "SBC #$00" in text, (
        f"far pointer {op} never ADC/SBC #0 into the bank:\n{text}")
    bank_op = "ADC #$00" if op == "+" else "SBC #$00"
    assert bank_op in text, f"expected {bank_op} for far {op}:\n{text}"


def test_far_add_runtime_offset_carries_into_bank():
    code = _probe("Q = P + N;")
    _has_bank_carry(code, "+")


def test_far_sub_runtime_offset_borrows_from_bank():
    code = _probe("Q = P - N;")
    _has_bank_carry(code, "-")


def test_far_add_assign_carries_into_bank():
    code = _probe("P += N;")
    _has_bank_carry(code, "+")


def test_immediate_base_add_carries_into_bank():
    code = _probe("Q = (0x7EFFFA as far *u8) + N;")
    _has_bank_carry(code, "+")
    # Bank of the immediate is loaded as an 8-bit immediate, then ADC #0.
    assert "LDA #$7E" in code
    i = code.index("LDA #$7E")
    assert code[i + 1] == "ADC #$00"


def test_scaled_far_u16_add_carries_into_bank():
    src = """
    #[zeropage(0x10)] static mut P: far *u16;
    #[zeropage(0x13)] static mut N: u16;
    #[used] fn probe() { P = P + N; }
    #[entry] fn main() -> ! { probe(); loop {} }
    """
    asm = compile_string(src, cfg_options=["snes"])
    fn = re.split(r"\n\s+RT[SL]\b", asm.split("\nprobe:", 1)[1], 1)[0]
    text = fn
    assert "ADC #$00" in text, f"scaled far *u16 add dropped bank carry:\n{text}"
