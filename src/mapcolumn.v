module mapcolumn (
    input  wire        clk,
    input  wire        i_reset,
    input  wire [31:0] i_column,
    output reg  [31:0] o_column
);
  wire [7:0] s0x2, s1x2, s2x2, s3x2;
  wire [7:0] s0x3, s1x3, s2x3, s3x3;
  wire [7:0] s0_post, s1_post, s2_post, s3_post;

  polymulx2 mult_s0x2 (
      .i_byte(i_column[31:24]),
      .o_byte(s0x2)
  );
  polymulx2 mult_s1x2 (
      .i_byte(i_column[23:16]),
      .o_byte(s1x2)
  );
  polymulx2 mult_s2x2 (
      .i_byte(i_column[15:8]),
      .o_byte(s2x2)
  );
  polymulx2 mult_s3x2 (
      .i_byte(i_column[7:0]),
      .o_byte(s3x2)
  );

  assign s0x3 = s0x2 ^ i_column[31:24];
  assign s1x3 = s1x2 ^ i_column[23:16];
  assign s2x3 = s2x2 ^ i_column[15:8];
  assign s3x3 = s3x2 ^ i_column[7:0];

  assign s0_post = s0x2 ^ s1x3 ^ i_column[15:8] ^ i_column[7:0];
  assign s1_post = i_column[31:24] ^ s1x2 ^ s2x3 ^ i_column[7:0];
  assign s2_post = i_column[31:24] ^ i_column[23:16] ^ s2x2 ^ s3x3;
  assign s3_post = s0x3 ^ i_column[23:16] ^ i_column[15:8] ^ s3x2;

  always @(posedge clk or negedge i_reset) begin
    if (!i_reset) o_column <= 32'b0;
    else o_column <= {s0_post, s1_post, s2_post, s3_post};
  end
endmodule
