//s'0c = ({02} * s0c) + ({03} * s1c) + s2c + s3c
//     = ({02} * s0c) + ({02} * s1c) + s1c + s2c + s3c
//     = {02} * (s0c + s1c) + s1c + s2c + s3c
//
//s'1c = s0c + {02} * (s1c + s2c) + s2c + s3c
//
//s'2c = s0c + s1c + {02} * (s2c + s3c) + s3c
//
//s'3c = {03} * s0c + s1c + s2c + {02} * s3c


module mixcolumns (
    input  wire       clk,
    input  wire       i_reset,
    input  wire [3:0] i_round,
    input  wire [7:0] i_state[0:3][0:3],
    output wire [7:0] o_state[0:3][0:3]
);
  localparam [3:0] NR = 4'd10;

  wire [7:0] mapped[0:3][0:3];
  reg [7:0] held[0:3][0:3];

  mapcolumns mapped_columns (
      .clk(clk),
      .i_reset(i_reset),
      .i_state(i_state),
      .o_state(mapped)
  );

  always @(posedge clk or negedge i_reset) begin
    if (!i_reset) begin
      for (integer r = 0; r < 4; r = r + 1)
        for (integer c = 0; c < 4; c = c + 1)
          held[r][c] <= 8'b0;
    end else begin
      for (integer r = 0; r < 4; r = r + 1)
        for (integer c = 0; c < 4; c = c + 1)
          held[r][c] <= i_state[r][c];
    end
  end

  genvar r, c;
  generate
    for (r = 0; r < 4; r = r + 1) begin : gen_row
      for (c = 0; c < 4; c = c + 1) begin : gen_col
        assign o_state[r][c] = (i_round == NR) ? held[r][c] : mapped[r][c];
      end
    end
  endgenerate
endmodule
