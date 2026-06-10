# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

@cocotb.test()
async def test_project(dut):
    dut._log.info("Start")

    # Set the clock period to 10 us (100 KHz)
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset")
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1

    dut._log.info("Test 1: After reset, output should be 0")
    # Hold IDLE (op_code=00) for one cycle and check
    await ClockCycles(dut.clk, 1)
    assert dut.uo_out.value == 0, f"Expected 0 after reset, got {dut.uo_out.value}"

    dut._log.info("Test 2: LOAD_BIAS - load bias value of 0 into accumulator")
    # OP_LOAD_BIAS = 2'b01, shift_val = 0 => ui_in = 0b01_000_000 = 0x40 = 64
    # bias value = uio_in[7:0] = 0 (zero bias)
    dut.ui_in.value = 0b01000000  # op_code=01 (LOAD_BIAS), shift_val=0
    dut.uio_in.value = 0          # bias = 0
    await ClockCycles(dut.clk, 1)

    dut._log.info("Test 3: MAC - weight=3, feature=2, product=6, acc=0+6=6")
    # OP_MAC = 2'b10 => ui_in = 0b10_000_000 = 0x80 = 128
    # weight[3:0] = uio_in[7:4] = 3 = 0b0011, feature[3:0] = uio_in[3:0] = 2 = 0b0010
    # uio_in = 0b0011_0010 = 0x32 = 50
    dut.ui_in.value = 0b10000000  # op_code=10 (MAC)
    dut.uio_in.value = 0b00110010  # weight=3, feature=2
    await ClockCycles(dut.clk, 1)

    dut._log.info("Test 4: ACTIVATE with shift_val=0 - ReLU(6 >> 0) = 6")
    # OP_ACTIVATE = 2'b11 => ui_in = 0b11_000_000 = 0xC0 = 192
    # shift_val = 0 => ui_in[2:0] = 0
    dut.ui_in.value = 0b11000000  # op_code=11 (ACTIVATE), shift_val=0
    dut.uio_in.value = 0
    # Wait 2 clock cycles: 1 to latch ACTIVATE, 1 to read result
    await ClockCycles(dut.clk, 2)

    # uo_out = {4'b0000, out_buffer} = {4'b0000, 4'd6} = 8'b00000110 = 6
    assert dut.uo_out.value == 6, f"Expected 6 after MAC(3,2) + ACTIVATE(shift=0), got {dut.uo_out.value}"
    dut._log.info(f"Test 4 passed: uo_out = {dut.uo_out.value} (expected 6)")

    dut._log.info("Test 5: Load bias, then MAC with negative product, ReLU should clamp to 0")
    # Load bias = 0
    dut.ui_in.value = 0b01000000  # LOAD_BIAS
    dut.uio_in.value = 0
    await ClockCycles(dut.clk, 1)

    # MAC: weight=-1 (0b1111), feature=4 (0b0100), product=-4
    # uio_in = 0b1111_0100 = 0xF4 = 244
    dut.ui_in.value = 0b10000000  # MAC
    dut.uio_in.value = 0b11110100  # weight=-1 (4-bit signed), feature=4
    await ClockCycles(dut.clk, 1)

    # ACTIVATE shift_val=0: ReLU(-4) = 0
    dut.ui_in.value = 0b11000000  # ACTIVATE, shift_val=0
    dut.uio_in.value = 0
    # Wait 2 clock cycles: 1 to latch ACTIVATE, 1 to read result
    await ClockCycles(dut.clk, 2)

    assert dut.uo_out.value == 0, f"Expected 0 for ReLU of negative value, got {dut.uo_out.value}"
    dut._log.info(f"Test 5 passed: ReLU clamped to 0 as expected")

    dut._log.info("All tests passed!")
