import cocotb
from cocotb.triggers import Timer


def xtime(a):
    """FIPS 197 section 4.2.1: multiply by x modulo x^8 + x^4 + x^3 + x + 1."""
    a <<= 1
    if a & 0x100:
        a ^= 0x11B
    return a & 0xFF


@cocotb.test()
async def polymulx2_all_bytes(dut):
    """Exhaustively check the multiply-by-x transform for every input byte."""
    for a in range(256):
        dut.i_byte.value = a
        await Timer(1, unit="ns")

        got = int(dut.o_byte.value)
        want = xtime(a)
        assert got == want, f"{a:#04x}: got {got:#04x}, expected {want:#04x}"
