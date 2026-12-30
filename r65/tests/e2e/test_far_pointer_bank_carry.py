# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""Far pointer +/- wraps at 16MB: bank byte takes the 16-bit carry/borrow.

i16 offsets are added as their 16-bit two's-complement bit pattern (unsigned
u16 add with bank carry). `p + (-6 as i16)` is `p + 0xFFFA`, which can
increment the bank; use `p - 6` to step backward across a boundary.
"""

from r65.tests.e2e import ExpectedState


def test_far_add_crosses_bank(e2e):
    result = e2e.run('''
        #[zeropage(0x20)] static mut OUT: [u8; 4];

        #[entry]
        fn main() {
            let p: far *u8 = 0x7EFFFA as far *u8;
            *p = 0xA1;
            let q: far *u8 = p + 6;
            *q = 0xB2;
            OUT[0] = q.bank_byte();
            OUT[1] = (q as u16 >> 8) as u8;
            OUT[2] = (q as u16) as u8;
            OUT[3] = *(0x7F0000 as far *u8);
        }
    ''', ExpectedState(memory={0x7E0020: [0x7F, 0x00, 0x00, 0xB2]}))
    assert result.success, f"Failures: {result.failures}"


def test_far_sub_crosses_bank(e2e):
    result = e2e.run('''
        #[zeropage(0x20)] static mut OUT: [u8; 4];

        #[entry]
        fn main() {
            *(0x7EFFFA as far *u8) = 0xC3;
            let p: far *u8 = 0x7F0004 as far *u8;
            let q: far *u8 = p - 10;
            OUT[0] = q.bank_byte();
            OUT[1] = (q as u16 >> 8) as u8;
            OUT[2] = (q as u16) as u8;
            OUT[3] = *q;
        }
    ''', ExpectedState(memory={0x7E0020: [0x7E, 0xFF, 0xFA, 0xC3]}))
    assert result.success, f"Failures: {result.failures}"


def test_far_add_assign_crosses_bank(e2e):
    result = e2e.run('''
        #[zeropage(0x10)] static mut P: far *u8;
        #[zeropage(0x20)] static mut OUT: [u8; 2];

        #[entry]
        fn main() {
            P = 0x7EFFFF as far *u8;
            P += 1;
            *P = 0xD4;
            OUT[0] = P.bank_byte();
            OUT[1] = *(0x7F0000 as far *u8);
        }
    ''', ExpectedState(memory={0x7E0020: [0x7F, 0xD4]}))
    assert result.success, f"Failures: {result.failures}"


def test_immediate_base_add_crosses_bank(e2e):
    result = e2e.run('''
        #[zeropage(0x16)] static mut N: u16;
        #[zeropage(0x20)] static mut OUT: [u8; 2];

        #[entry]
        fn main() {
            N = 3;
            let q: far *u8 = (0x7EFFFF as far *u8) + N;
            *q = 0xE5;
            OUT[0] = q.bank_byte();
            OUT[1] = *(0x7F0002 as far *u8);
        }
    ''', ExpectedState(memory={0x7E0020: [0x7F, 0xE5]}))
    assert result.success, f"Failures: {result.failures}"


def test_scaled_far_u16_add_crosses_bank(e2e):
    result = e2e.run('''
        #[zeropage(0x14)] static mut N: u16;
        #[zeropage(0x20)] static mut OUT: u16;

        #[entry]
        fn main() {
            N = 2;
            let p: far *u16 = 0x7EFFFE as far *u16;
            let q: far *u16 = p + N;   // +4 bytes -> 0x7F0002
            *q = 0x1234;
            OUT = *(0x7F0002 as far *u16);
        }
    ''', ExpectedState(memory={0x7E0020: [0x34, 0x12]}))
    assert result.success, f"Failures: {result.failures}"


def test_negative_i16_offset_is_unsigned_16bit_add(e2e):
    """p + (-6 as i16) adds 0xFFFA; the 16-bit carry updates the bank.

    0x7E0005 + 0xFFFA = 0x7EFFFF (no overflow).
    0x7E0006 + 0xFFFA = 0x7F0000 (overflow, bank increments).
    Step backward across a bank with `p - 6`, not a negative add.
    """
    result = e2e.run('''
        #[zeropage(0x20)] static mut OUT: [u8; 4];

        #[entry]
        fn main() {
            let n: i16 = -6;
            let a: far *u8 = (0x7E0005 as far *u8) + n;
            let b: far *u8 = (0x7E0006 as far *u8) + n;
            OUT[0] = a.bank_byte();
            OUT[1] = (a as u16 >> 8) as u8;
            OUT[2] = b.bank_byte();
            OUT[3] = (b as u16) as u8;
        }
    ''', ExpectedState(memory={0x7E0020: [0x7E, 0xFF, 0x7F, 0x00]}))
    assert result.success, f"Failures: {result.failures}"
