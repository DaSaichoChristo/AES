// One AES-128 encryption round (FIPS 197 section 5.1):
//   SubBytes -> ShiftRows -> MixColumns -> AddRoundKey
// MixColumns is bypassed when i_round == 10 (the final round).
module cypher (
    input  wire         clk,
    input  wire         i_reset,
    input  wire         i_start,
    input  wire [3:0]   i_round,
    input  wire [127:0] i_round_key,
    input  wire [7:0]   i_state[0:3][0:3],
    output reg  [7:0]   o_state[0:3][0:3],
    output reg          o_valid
);
  localparam IDLE     = 3'd0;
  localparam WAIT_SUB = 3'd1;
  localparam POST_SUB = 3'd2;
  localparam OUT      = 3'd3;

  reg [2:0] fsm_state;
  reg [1:0] valid_count;
  reg [3:0] round;
  reg [127:0] round_key;
  reg [7:0] state_in[0:3][0:3];
  reg [7:0] sub_result[0:3][0:3];

  wire [7:0] sub_state[0:3][0:3];
  wire sub_valid;

  subbytes u_subbytes (
      .clk(clk),
      .i_state(state_in),
      .o_state(sub_state),
      .valid(sub_valid)
  );

  wire [7:0] shifted[0:3][0:3];
  shiftrows u_shiftrows (
      .i_state(sub_result),
      .o_state(shifted)
  );

  wire [7:0] mixed[0:3][0:3];
  mixcolumns u_mixcolumns (
      .clk(clk),
      .i_reset(i_reset),
      .i_round(round),
      .i_state(shifted),
      .o_state(mixed)
  );

  wire [7:0] added[0:3][0:3];
  addroundkey u_addroundkey (
      .i_state(mixed),
      .i_round_key(round_key),
      .o_state(added)
  );

  always @(posedge clk or negedge i_reset) begin
    if (!i_reset) begin
      fsm_state <= IDLE;
      valid_count <= 2'd0;
      round <= 4'd0;
      round_key <= 128'b0;
      o_valid <= 1'b0;
      for (integer r = 0; r < 4; r = r + 1) begin
        for (integer c = 0; c < 4; c = c + 1) begin
          state_in[r][c] <= 8'b0;
          sub_result[r][c] <= 8'b0;
          o_state[r][c] <= 8'b0;
        end
      end
    end else begin
      o_valid <= 1'b0;

      case (fsm_state)
        IDLE: begin
          if (i_start) begin
            round <= i_round;
            round_key <= i_round_key;
            for (integer r = 0; r < 4; r = r + 1)
              for (integer c = 0; c < 4; c = c + 1)
                state_in[r][c] <= i_state[r][c];
            valid_count <= 2'd0;
            fsm_state <= WAIT_SUB;
          end
        end

        WAIT_SUB: begin
          // subbytes free-runs. Wait for three valid pulses so the captured
          // output is guaranteed to come from the newly loaded state: up to
          // two pulses can still belong to blocks sampled before the load.
          if (sub_valid) begin
            if (valid_count == 2'd2) begin
              for (integer r = 0; r < 4; r = r + 1)
                for (integer c = 0; c < 4; c = c + 1)
                  sub_result[r][c] <= sub_state[r][c];
              fsm_state <= POST_SUB;
            end else begin
              valid_count <= valid_count + 2'd1;
            end
          end
        end

        POST_SUB: begin
          // Let mixcolumns register the shifted state.
          fsm_state <= OUT;
        end

        OUT: begin
          for (integer r = 0; r < 4; r = r + 1)
            for (integer c = 0; c < 4; c = c + 1)
              o_state[r][c] <= added[r][c];
          o_valid <= 1'b1;
          fsm_state <= IDLE;
        end

        default: fsm_state <= IDLE;
      endcase
    end
  end
endmodule
