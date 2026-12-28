"""A dereference of a constant far address.

The pointer reached codegen as an immediate, which indirect addressing cannot
use, so `*(0x7F0010 as far *u8)` failed to compile.
"""

import pytest

from r65.tests.e2e import E2ETest, ExpectedState

SOURCE = '''
struct P { a: u8, b: u16 }

#[lowram(0x0320)] static mut W: [u8; 7];

#[inline(never)]
fn at() -> u8 { return 2; }

#[entry]
fn main() {
    *(0x7F0010 as far *u8) = 0x5A;
    *(0x7F0012 as far *u16) = 0x1234;
    W[0] = *(0x7F0010 as far *u8);
    let v: u16 = *(0x7F0012 as far *u16);
    W[1] = v as u8;
    W[2] = (v >> 8) as u8;
    (0x7F0020 as far *P).b = 0x0708;
    let w: u16 = (0x7F0020 as far *P).b;
    W[3] = w as u8;
    W[4] = (w >> 8) as u8;
    let i: u8 = at();
    (0x7F0030 as far *u8)[i] = 9;
    W[5] = (0x7F0030 as far *u8)[i];
    W[6] = *(0x7F0032 as far *u8);
}
'''


@pytest.mark.parametrize("abi", ["Default", "FixedStack"])
def test_constant_far_address_dereference(abi):
    result = E2ETest(abi=abi).run(
        SOURCE, ExpectedState(memory={0x7E0320: [0x5A, 0x34, 0x12, 8, 7, 9, 9]}))
    assert result.success, f"{result.error} {result.failures}"
