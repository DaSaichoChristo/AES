import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

NR = 10

with open("../common/sbox.mem") as f:
    SBOX = [int(x, 16) & 0xFF for x in f if x.strip()]

RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


def xtime(a):
    a <<= 1
    if a & 0x100:
        a ^= 0x11B
    return a & 0xFF


def key_expansion(key):
    words = [key[i : i + 4] for i in range(0, 16, 4)]
    for i in range(4, 44):
        temp = words[i - 1]
        if i % 4 == 0:
            temp = bytes(SBOX[b] for b in temp[1:] + temp[:1])
            temp = bytes([temp[0] ^ RCON[i // 4 - 1]]) + temp[1:]
        words.append(bytes(a ^ b for a, b in zip(words[i - 4], temp)))
    return [b"".join(words[4 * r : 4 * r + 4]) for r in range(11)]


def to_state(block):
    return [[block[4 * c + r] for c in range(4)] for r in range(4)]


def aes_encrypt(key, plaintext):
    state = to_state(plaintext)
    rks = key_expansion(key)

    for c in range(4):
        for r in range(4):
            state[r][c] ^= rks[0][4 * c + r]

    for rnd in range(1, NR + 1):
        state = [[SBOX[state[r][c]] for c in range(4)] for r in range(4)]
        state = [[state[r][(c + r) % 4] for c in range(4)] for r in range(4)]
        if rnd != NR:
            mixed = [[0] * 4 for _ in range(4)]
            for c in range(4):
                s0, s1, s2, s3 = [state[r][c] for r in range(4)]
                mixed[0][c] = xtime(s0) ^ xtime(s1) ^ s1 ^ s2 ^ s3
                mixed[1][c] = s0 ^ xtime(s1) ^ xtime(s2) ^ s2 ^ s3
                mixed[2][c] = s0 ^ s1 ^ xtime(s2) ^ xtime(s3) ^ s3
                mixed[3][c] = xtime(s0) ^ s0 ^ s1 ^ s2 ^ xtime(s3)
            state = mixed
        for c in range(4):
            for r in range(4):
                state[r][c] ^= rks[rnd][4 * c + r]

    return bytes(state[r][c] for c in range(4) for r in range(4))


async def reset(dut):
    dut.i_reset.value = 0
    dut.i_start.value = 0
    dut.i_key.value = 0
    dut.i_plaintext.value = 0
    for _ in range(2):
        await RisingEdge(dut.clk)
    dut.i_reset.value = 1
    await FallingEdge(dut.clk)


async def encrypt_block(dut, key, plaintext):
    dut.i_key.value = int.from_bytes(key, "little")
    dut.i_plaintext.value = int.from_bytes(plaintext, "little")
    dut.i_start.value = 1
    await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.i_start.value = 0

    for _ in range(2000):
        await RisingEdge(dut.clk)
        await ReadOnly()
        if int(dut.o_valid.value):
            got = int(dut.o_ciphertext.value).to_bytes(16, "little")
            await FallingEdge(dut.clk)
            return got
        await FallingEdge(dut.clk)

    assert False, "top did not assert o_valid"


@cocotb.test()
async def top_fips_vectors(dut):
    """Check the FIPS 197 Appendix B and C.1 AES-128 known-answer vectors."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset(dut)

    vectors = [
        (
            bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c"),
            bytes.fromhex("3243f6a8885a308d313198a2e0370734"),
            bytes.fromhex("3925841d02dc09fbdc118597196a0b32"),
        ),
        (
            bytes.fromhex("000102030405060708090a0b0c0d0e0f"),
            bytes.fromhex("00112233445566778899aabbccddeeff"),
            bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a"),
        ),
    ]

    for key, plaintext, expected in vectors:
        got = await encrypt_block(dut, key, plaintext)
        assert got == expected, f"got {got.hex()}, expected {expected.hex()}"


@cocotb.test()
async def top_random_blocks(dut):
    """Check random blocks against a Python AES reference."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset(dut)

    for _ in range(6):
        key = random.randbytes(16)
        plaintext = random.randbytes(16)
        got = await encrypt_block(dut, key, plaintext)
        expected = aes_encrypt(key, plaintext)
        assert got == expected, (
            f"key={key.hex()} plaintext={plaintext.hex()}: "
            f"got {got.hex()}, expected {expected.hex()}"
        )
