import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

NR = 10


def xtime(a):
    """FIPS 197 section 4.2.1: multiply by x modulo x^8 + x^4 + x^3 + x + 1."""
    a <<= 1
    if a & 0x100:
        a ^= 0x11B
    return a & 0xFF


def mix_column(s):
    """FIPS 197 section 5.1.3: multiply one column by the fixed matrix."""
    s0, s1, s2, s3 = s
    return [
        xtime(s0) ^ xtime(s1) ^ s1 ^ s2 ^ s3,
        s0 ^ xtime(s1) ^ xtime(s2) ^ s2 ^ s3,
        s0 ^ s1 ^ xtime(s2) ^ xtime(s3) ^ s3,
        xtime(s0) ^ s0 ^ s1 ^ s2 ^ xtime(s3),
    ]


def mix_columns(state):
    out = [[0] * 4 for _ in range(4)]
    for c in range(4):
        mapped = mix_column([state[r][c] for r in range(4)])
        for r in range(4):
            out[r][c] = mapped[r]
    return out


def set_state(dut, name, st):
    for r in range(4):
        for c in range(4):
            dut[f"{name}[{4 * r + c}]"].value = st[r][c]


def read_state(dut, name):
    return [[int(dut[f"{name}[{4 * r + c}]"].value) for c in range(4)] for r in range(4)]


async def reset(dut):
    dut.i_reset.value = 0
    dut.i_round.value = 0
    set_state(dut, "i_state", [[0] * 4 for _ in range(4)])
    for _ in range(2):
        await RisingEdge(dut.clk)
    dut.i_reset.value = 1
    await FallingEdge(dut.clk)


async def apply(dut, state, rnd):
    set_state(dut, "i_state", state)
    dut.i_round.value = rnd
    await RisingEdge(dut.clk)
    await ReadOnly()

    got = read_state(dut, "o_state")
    await FallingEdge(dut.clk)
    return got


@cocotb.test()
async def mixcolumns_rounds(dut):
    """Check mapping before the final round and bypass at the final round."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset(dut)

    states = [
        [
            [0xDB, 0, 0, 0],
            [0x13, 0, 0, 0],
            [0x53, 0, 0, 0],
            [0x45, 0, 0, 0],
        ]
    ]
    for r in range(4):
        for c in range(4):
            for value in range(256):
                state = [[0] * 4 for _ in range(4)]
                state[r][c] = value
                states.append(state)
    states += [
        [[random.randrange(256) for _ in range(4)] for _ in range(4)]
        for _ in range(32)
    ]

    for state in states:
        got = await apply(dut, state, random.randrange(NR))
        want = mix_columns(state)
        assert got == want, f"round < {NR}: {state}: got {got}, expected {want}"

    for _ in range(64):
        state = [[random.randrange(256) for _ in range(4)] for _ in range(4)]
        got = await apply(dut, state, NR)
        assert got == state, f"final round: got {got}, expected {state}"
