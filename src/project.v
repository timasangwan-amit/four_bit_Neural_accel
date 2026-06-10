/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module tt_um_four_bit_nn_accel(
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when design is powered
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

    // --- Tiny Tapeout IO Mapping ---
    // Inputs (ui_in):
    //   [7:6] -> Command OP Code (00=IDLE, 01=LOAD_BIAS, 10=MAC, 11=ACTIVATE)
    //   [5:3] -> Unused / Grounded
    //   [2:0] -> Target shift value for scaling (used during ACTIVATE)
    // Bidirectional Pins (uio_in) used as the 8-bit split input bus:
    //   [7:4] -> 4-bit Signed Weight (W)
    //   [3:0] -> 4-bit Signed Activation / Feature (X)
    
    // Assign unused bi-directional pins to high-impedance input mode
    assign uio_oe  = 8'b00000000; 
    assign uio_out = 8'b00000000;

    // --- State Encoding ---
    localparam OP_IDLE      = 2'b00;
    localparam OP_LOAD_BIAS = 2'b01;
    localparam OP_MAC       = 2'b10;
    localparam OP_ACTIVATE  = 2'b11;

    // --- Internal Registers ---
    reg signed [10:0] accumulator; // 11 bits to prevent any intermediate overflow
    reg        [3:0]  out_buffer;

    // Extract commands and values
    wire [1:0]        op_code = ui_in[7:6];
    wire [2:0]        shift_val = ui_in[2:0];
    wire signed [3:0] weight    = uio_in[7:4];
    wire signed [3:0] feature   = uio_in[3:0];

    // Signed multiplier logic
    wire signed [7:0] product = weight * feature;
    reg signed [10:0] scaled_acc;
    // --- Execution Control Pipeline ---
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            accumulator <= 11'sd0;
            out_buffer  <= 4'b0000;
        end else if (ena) begin
            case (op_code)
                
                OP_IDLE: begin
                    // Spin / Hold current states
                end

                OP_LOAD_BIAS: begin
                    // Sign extend the incoming 8-bit dynamic bias configuration into the accumulator
                    accumulator <= $signed({uio_in[7:0]});
                end

                OP_MAC: begin
                    // Perform Accumulate: Acc = Acc + (W * X)
                    accumulator <= accumulator + $signed(product);
                end

                OP_ACTIVATE: begin
                    // 1. Scale/Quantize down via dynamic right shifting
                    
                    scaled_acc = accumulator >>> shift_val;

                    // 2. Rectified Linear Unit (ReLU) + Hard Saturation Logic
                    if (scaled_acc < 11'sd0) begin
                        out_buffer <= 4'sb0000;       // ReLU execution floor
                    end else if (scaled_acc > 11'sd7) begin
                        out_buffer <= 4'sb0111;       // Saturated Maximum Positive Quantization Wall (+7)
                    end else begin
                        out_buffer <= scaled_acc[3:0]; // Safe slice mapping
                    end
                end
                
                default: begin
                    accumulator <= accumulator;
                end
            endcase
        end
    end

    // Direct read pipeline mapping
    assign uo_out = {4'b0000, out_buffer};

endmodule
