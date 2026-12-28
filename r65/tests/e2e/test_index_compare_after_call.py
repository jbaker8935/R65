"""A loop bound in a stack slot, compared with a counter held in X/Y, after a
call in a D = S function.

The compare was emitted as `CPY dp`, but D is only set back to S after a call
when a far dereference follows, so the bound came from the caller's direct page.
"""

from r65.tests.e2e import E2ETest, ExpectedState

SOURCE = '''
#[lowram(0x0320)] static mut W: [u16; 2];

#[inline(never)]
fn rd(o: u16) -> u8 { return (o & 0xFF) as u8; }

#[inline(never)]
fn walk(p: far *u8, count: u16) -> u16 {
    let n: u16 = count + (p[0] as u16);
    let mut o: u16 = 0;
    let mut i: u16 = 0;
    while i < n {
        o = o + 1 + (rd(o) as u16);
        i++;
    }
    return o;
}

#[entry]
fn main() {
    W[1] = 0;
    W[0] = walk(&W[1] as far *u8, 3);
}
'''


def test_index_compare_against_stack_slot_after_a_call():
    result = E2ETest().run(SOURCE, ExpectedState(memory={0x7E0320: [7, 0]}))
    assert result.success, f"{result.error} {result.failures}"
