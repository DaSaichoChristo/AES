// AES-128 key expansion (FIPS 197 section 5.2).
//
// Round keys use the same 128-bit byte ordering as state.v and addroundkey.v:
// key byte in[r + 4c] is stored at round_key[8 * (r + 4c) +: 8].
//
// i_load captures round key 0 from i_key. Each i_next computes the next
// round key (rounds 1..10) using the four S-box lookups; o_round_key updates
// one clock cycle after i_next is accepted and o_valid marks the new key.
module keyexpansion (
    input  wire         clk,
    input  wire         i_reset,
    input  wire         i_load,
    input  wire [127:0] i_key,
    input  wire         i_next,
    output reg  [127:0] o_round_key,
    output reg          o_valid
);
  reg [3:0] round;
  reg       pending;

  // S-box lookups for g(w[3]): RotWord then SubWord.
  // Word bytes are old[12], old[13], old[14], old[15]:
  // RotWord gives old[13], old[14], old[15], old[12].
  wire [7:0] sub_in0 = o_round_key[8 * 13 +: 8];
  wire [7:0] sub_in1 = o_round_key[8 * 14 +: 8];
  wire [7:0] sub_in2 = o_round_key[8 * 15 +: 8];
  wire [7:0] sub_in3 = o_round_key[8 * 12 +: 8];
  wire [7:0] sub_out0, sub_out1, sub_out2, sub_out3;
  wire       unused_valid0, unused_valid1, unused_valid2, unused_valid3;

  sbox sbox0 (
      .clk(clk),
      .raddr(sub_in0),
      .valid_in(1'b1),
      .data_out(sub_out0),
      .valid_out(unused_valid0)
  );
  sbox sbox1 (
      .clk(clk),
      .raddr(sub_in1),
      .valid_in(1'b1),
      .data_out(sub_out1),
      .valid_out(unused_valid1)
  );
  sbox sbox2 (
      .clk(clk),
      .raddr(sub_in2),
      .valid_in(1'b1),
      .data_out(sub_out2),
      .valid_out(unused_valid2)
  );
  sbox sbox3 (
      .clk(clk),
      .raddr(sub_in3),
      .valid_in(1'b1),
      .data_out(sub_out3),
      .valid_out(unused_valid3)
  );

  function automatic [7:0] rcon(input [3:0] r);
    case (r)
      4'd1:  rcon = 8'h01;
      4'd2:  rcon = 8'h02;
      4'd3:  rcon = 8'h04;
      4'd4:  rcon = 8'h08;
      4'd5:  rcon = 8'h10;
      4'd6:  rcon = 8'h20;
      4'd7:  rcon = 8'h40;
      4'd8:  rcon = 8'h80;
      4'd9:  rcon = 8'h1B;
      4'd10: rcon = 8'h36;
      default: rcon = 8'h00;
    endcase
  endfunction

  // Bytes of the next round key derived from the current one.
  wire [7:0] old [0:15];
  wire [7:0] g0 = sub_out0 ^ rcon(round + 4'd1);
  wire [7:0] next [0:15];

  genvar i;
  generate
    for (i = 0; i < 16; i = i + 1) begin : gen_old
      assign old[i] = o_round_key[8 * i +: 8];
    end
  endgenerate

  assign next[0]  = old[0]  ^ g0;
  assign next[1]  = old[1]  ^ sub_out1;
  assign next[2]  = old[2]  ^ sub_out2;
  assign next[3]  = old[3]  ^ sub_out3;
  assign next[4]  = old[4]  ^ next[0];
  assign next[5]  = old[5]  ^ next[1];
  assign next[6]  = old[6]  ^ next[2];
  assign next[7]  = old[7]  ^ next[3];
  assign next[8]  = old[8]  ^ next[4];
  assign next[9]  = old[9]  ^ next[5];
  assign next[10] = old[10] ^ next[6];
  assign next[11] = old[11] ^ next[7];
  assign next[12] = old[12] ^ next[8];
  assign next[13] = old[13] ^ next[9];
  assign next[14] = old[14] ^ next[10];
  assign next[15] = old[15] ^ next[11];

  always @(posedge clk or negedge i_reset) begin
    if (!i_reset) begin
      o_round_key <= 128'b0;
      o_valid <= 1'b0;
      pending <= 1'b0;
      round <= 4'd0;
    end else if (i_load) begin
      o_round_key <= i_key;
      o_valid <= 1'b1;
      pending <= 1'b0;
      round <= 4'd0;
    end else if (i_next && !pending && round < 4'd10) begin
      // Issue the S-box reads against the current round key.
      pending <= 1'b1;
      o_valid <= 1'b0;
    end else if (pending) begin
      for (integer k = 0; k < 16; k = k + 1)
        o_round_key[8 * k +: 8] <= next[k];
      round <= round + 4'd1;
      o_valid <= 1'b1;
      pending <= 1'b0;
    end
  end
endmodule
