import random

import cocotb
from cocotb.triggers import Timer


def xor_state_key(state, key):
    """FIPS 197 section 5.1.4: state[r][c] ^= key_byte[r + 4c]."""
    return [[state[r][c] ^ key[4 * c + r] for c in range(4)] for r in range(4)]


def set_state(dut, name, st):
    for r in range(4):
        for c in range(4):
            dut[f"{name}[{4 * r + c}]"].value = st[r][c]


def read_state(dut, name):
    return [[int(dut[f"{name}[{4 * r + c}]"].value) for c in range(4)] for r in range(4)]


@cocotb.test()
async def addroundkey_xor(dut):
    """Check AddRoundKey against FIPS 197 and random state/key pairs."""
    fips_key = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    fips_state = bytes.fromhex("00112233445566778899aabbccddeeff")
    expected = bytes.fromhex("00102030405060708090a0b0c0d0e0f0")

    cases = [
        (
            [[fips_state[4 * c + r] for c in range(4)] for r in range(4)],
            fips_key,
            [[expected[4 * c + r] for c in range(4)] for r in range(4)],
        )
    ]

    for _ in range(64):
        state = [[random.randrange(256) for _ in range(4)] for _ in range(4)]
        key = random.randbytes(16)
        cases.append((state, key, xor_state_key(state, key)))

    for state, key, want in cases:
        set_state(dut, "i_state", state)
        dut.i_round_key.value = int.from_bytes(key, "little")
        await Timer(1, unit="ns")

        got = read_state(dut, "o_state")
        assert got == want, f"key={key.hex()}: got {got}, expected {want}"
