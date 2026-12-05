module mapcolumns (
    input  wire       clk,
    input  wire       i_reset,
    input  wire [7:0] i_state[0:3][0:3],
    output wire [7:0] o_state[0:3][0:3]
);
  wire [31:0] column_in[0:3];
  wire [31:0] column_out[0:3];

  genvar c;
  generate
    for (c = 0; c < 4; c = c + 1) begin : gen_column
      assign column_in[c] = {
        i_state[0][c], i_state[1][c], i_state[2][c], i_state[3][c]
      };

      mapcolumn column (
          .clk(clk),
          .i_reset(i_reset),
          .i_column(column_in[c]),
          .o_column(column_out[c])
      );

      assign o_state[0][c] = column_out[c][31:24];
      assign o_state[1][c] = column_out[c][23:16];
      assign o_state[2][c] = column_out[c][15:8];
      assign o_state[3][c] = column_out[c][7:0];
    end
  endgenerate
endmodule
