import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


def load_sbox():
    with open("../common/sbox.mem") as f:
        return [int(x, 16) & 0xFF for x in f if x.strip()]


def key_expansion(key):
    sbox = load_sbox()
    words = [key[i : i + 4] for i in range(0, 16, 4)]
    for i in range(4, 44):
        temp = words[i - 1]
        if i % 4 == 0:
            temp = [sbox[b] for b in temp[1:] + temp[:1]]
            temp[0] ^= RCON[i // 4 - 1]
            temp = bytes(temp)
        words.append(bytes(a ^ b for a, b in zip(words[i - 4], temp)))
    return [b"".join(words[4 * r : 4 * r + 4]) for r in range(11)]


async def reset(dut):
    dut.i_reset.value = 0
    dut.i_load.value = 0
    dut.i_key.value = 0
    dut.i_next.value = 0
    for _ in range(2):
        await RisingEdge(dut.clk)
    dut.i_reset.value = 1
    await FallingEdge(dut.clk)


async def load_key(dut, key):
    dut.i_key.value = int.from_bytes(key, "little")
    dut.i_load.value = 1
    await RisingEdge(dut.clk)
    await ReadOnly()
    value = int(dut.o_round_key.value)
    assert int(dut.o_valid.value) == 1
    await FallingEdge(dut.clk)
    dut.i_load.value = 0
    return value


async def next_key(dut):
    dut.i_next.value = 1
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.o_valid.value) == 0
    await FallingEdge(dut.clk)
    dut.i_next.value = 0
    await RisingEdge(dut.clk)
    await ReadOnly()
    value = int(dut.o_round_key.value)
    assert int(dut.o_valid.value) == 1
    await FallingEdge(dut.clk)
    return value


@cocotb.test()
async def keyexpansion_fips(dut):
    """Check the FIPS 197 Appendix A.3 key schedule."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset(dut)

    key = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
    expected = [
        "2b7e151628aed2a6abf7158809cf4f3c",
        "a0fafe1788542cb123a339392a6c7605",
        "f2c295f27a96b9435935807a7359f67f",
        "3d80477d4716fe3e1e237e446d7a883b",
        "ef44a541a8525b7fb671253bdb0bad00",
        "d4d1c6f87c839d87caf2b8bc11f915bc",
        "6d88a37a110b3efddbf98641ca0093fd",
        "4e54f70e5f5fc9f384a64fb24ea6dc4f",
        "ead27321b58dbad2312bf5607f8d292f",
        "ac7766f319fadc2128d12941575c006e",
        "d014f9a8c9ee2589e13f0cc8b6630ca6",
    ]

    got = await load_key(dut, key)
    assert got == int.from_bytes(bytes.fromhex(expected[0]), "little")

    for want in expected[1:]:
        got = await next_key(dut)
        assert int(dut.o_valid.value) == 1
        assert got == int.from_bytes(bytes.fromhex(want), "little"), (
            f"got {got.to_bytes(16, 'little').hex()}, expected {want}"
        )

    # No more round keys after round 10.
    await FallingEdge(dut.clk)
    dut.i_next.value = 1
    await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.i_next.value = 0
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.o_round_key.value) == int.from_bytes(
        bytes.fromhex(expected[10]), "little"
    )


@cocotb.test()
async def keyexpansion_random(dut):
    """Check random keys against a Python reference implementation."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset(dut)

    for _ in range(8):
        key = random.randbytes(16)
        expected = key_expansion(key)

        got = await load_key(dut, key)
        assert got == int.from_bytes(expected[0], "little")

        for want in expected[1:]:
            got = await next_key(dut)
            assert int(dut.o_valid.value) == 1
            assert got == int.from_bytes(want, "little"), (
                f"key={key.hex()}: got {got.to_bytes(16, 'little').hex()}, "
                f"expected {want.hex()}"
            )
