module polymulx2 (
    input  wire [7:0] i_byte,
    output wire [7:0] o_byte
);
  // Local param
  localparam [7:0] POLY = 8'h1B;

  // some declaration
  wire [7:0] shifted = i_byte << 1;
  wire [7:0] reduced = shifted ^ POLY;

  assign o_byte = i_byte[7] ? reduced : shifted;
endmodule


