module addroundkey (
    input  wire [7:0] i_state[0:3][0:3],
    input  wire [127:0] i_round_key,
    output wire [7:0] o_state[0:3][0:3]
);
  // FIPS 197 section 3.4: byte in[r + 4c] is stored at state[r][c].
  // The round key uses the same byte ordering as the 128-bit input block,
  // so key byte in[r + 4c] is i_round_key[8 * (r + 4c) +: 8].
  genvar r, c;
  generate
    for (r = 0; r < 4; r = r + 1) begin : gen_row
      for (c = 0; c < 4; c = c + 1) begin : gen_col
        assign o_state[r][c] = i_state[r][c] ^ i_round_key[8 * (r + 4 * c) +: 8];
      end
    end
  endgenerate
endmodule
