import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

NR = 10


def load_sbox():
    with open("../common/sbox.mem") as f:
        return [int(x, 16) & 0xFF for x in f if x.strip()]


SBOX = load_sbox()


def xtime(a):
    a <<= 1
    if a & 0x100:
        a ^= 0x11B
    return a & 0xFF


def sub_bytes(state):
    return [[SBOX[state[r][c]] for c in range(4)] for r in range(4)]


def shift_rows(st):
    return [[st[r][(c + r) % 4] for c in range(4)] for r in range(4)]


def mix_column(s):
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


def add_round_key(state, key):
    return [[state[r][c] ^ key[4 * c + r] for c in range(4)] for r in range(4)]


def aes_round(state, key, rnd):
    st = shift_rows(sub_bytes(state))
    if rnd != NR:
        st = mix_columns(st)
    return add_round_key(st, key)


def key_expansion(key):
    rcon = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]
    words = [key[i : i + 4] for i in range(0, 16, 4)]
    for i in range(4, 44):
        temp = words[i - 1]
        if i % 4 == 0:
            temp = bytes(SBOX[b] for b in temp[1:] + temp[:1])
            temp = bytes([temp[0] ^ rcon[i // 4 - 1]]) + temp[1:]
        words.append(bytes(a ^ b for a, b in zip(words[i - 4], temp)))
    return [b"".join(words[4 * r : 4 * r + 4]) for r in range(11)]


def to_state(block):
    return [[block[4 * c + r] for c in range(4)] for r in range(4)]


def from_state(st):
    return bytes(st[r][c] for c in range(4) for r in range(4))


def set_state(dut, name, st):
    for r in range(4):
        for c in range(4):
            dut[f"{name}[{4 * r + c}]"].value = st[r][c]


def read_state(dut, name):
    return [[int(dut[f"{name}[{4 * r + c}]"].value) for c in range(4)] for r in range(4)]


async def reset(dut):
    dut.i_reset.value = 0
    dut.i_start.value = 0
    dut.i_round.value = 0
    dut.i_round_key.value = 0
    set_state(dut, "i_state", [[0] * 4 for _ in range(4)])
    for _ in range(2):
        await RisingEdge(dut.clk)
    dut.i_reset.value = 1
    await FallingEdge(dut.clk)


async def apply_round(dut, state, key, rnd):
    set_state(dut, "i_state", state)
    dut.i_round.value = rnd
    dut.i_round_key.value = int.from_bytes(key, "little")
    dut.i_start.value = 1
    await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.i_start.value = 0

    for _ in range(32):
        await RisingEdge(dut.clk)
        await ReadOnly()
        if int(dut.o_valid.value):
            got = read_state(dut, "o_state")
            await FallingEdge(dut.clk)
            return got

    assert False, "cypher did not assert o_valid"


@cocotb.test()
async def cypher_fips_rounds(dut):
    """Run all 10 rounds for the FIPS 197 Appendix B example."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset(dut)

    key = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
    block = bytes.fromhex("3243f6a8885a308d313198a2e0370734")
    round_keys = key_expansion(key)

    state = add_round_key(to_state(block), round_keys[0])
    for rnd in range(1, 11):
        got = await apply_round(dut, state, round_keys[rnd], rnd)
        want = aes_round(state, round_keys[rnd], rnd)
        assert got == want, (
            f"round {rnd}: got {from_state(got).hex()}, "
            f"expected {from_state(want).hex()}"
        )
        state = want

    assert from_state(state).hex() == "3925841d02dc09fbdc118597196a0b32"


@cocotb.test()
async def cypher_random_rounds(dut):
    """Check random states and round keys for middle and final rounds."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset(dut)

    for _ in range(24):
        state = [[random.randrange(256) for _ in range(4)] for _ in range(4)]
        key = random.randbytes(16)
        rnd = random.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
        got = await apply_round(dut, state, key, rnd)
        want = aes_round(state, key, rnd)
        assert got == want, (
            f"round {rnd}: got {from_state(got).hex()}, "
            f"expected {from_state(want).hex()}"
        )
