"""The second value of a `u8, u8` return (B) used as a stack argument.

It was coalesced into B, but the stack push had no B case and sent A, so the
callee saw the first value twice.
"""

import pytest

from r65.tests.e2e import E2ETest, ExpectedState

SOURCE = '''
#[lowram(0x0320)] static mut W: [u8; 6];

#[inline(never)]
fn pair(n: u8) -> u8, u8 { return n + 1, n + 2; }

#[inline(never)]
fn take(g: far *u8, x: u8, y: u8) -> u8 {
    *g = x;
    return y;
}

#[inline(never)]
fn go(n: u8) {
    let a, b = pair(n);
    W[1] = take(&W[0] as far *u8, a, b);
    let c, d = pair(n);
    W[3] = take(&W[2] as far *u8, d, c);
    let e, f = pair(n);
    W[5] = take(&W[4] as far *u8, f, f);
}

#[entry]
fn main() {
    go(3);
}
'''


@pytest.mark.parametrize("abi", ["Default", "FixedStack"])
def test_b_return_value_as_stack_argument(abi):
    result = E2ETest(abi=abi).run(
        SOURCE, ExpectedState(memory={0x7E0320: [4, 5, 5, 4, 5, 5]}))
    assert result.success, f"{result.error} {result.failures}"
