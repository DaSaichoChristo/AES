// AES-128 encryption top level (FIPS 197).
// Byte ordering matches state.v/addroundkey.v: byte 0 is in bits [7:0].
module top (
    input  wire          clk,
    input  wire          i_reset,
    input  wire          i_start,
    input  wire [127:0]  i_key,
    input  wire [127:0]  i_plaintext,
    output wire [127:0]  o_ciphertext,
    output reg           o_valid,
    output wire          o_busy
);
  localparam IDLE       = 3'd0;
  localparam INIT       = 3'd1;
  localparam NEXT_KEY   = 3'd2;
  localparam WAIT_KEY   = 3'd3;
  localparam WAIT_ROUND = 3'd4;

  reg [2:0] fsm;
  reg [3:0] round;
  reg [127:0] plaintext;
  reg [7:0] state_reg[0:3][0:3];

  assign o_busy = (fsm != IDLE);

  // Pack the final state back into the 128-bit output format.
  genvar gr, gc;
  generate
    for (gr = 0; gr < 4; gr = gr + 1) begin : gen_out_row
      for (gc = 0; gc < 4; gc = gc + 1) begin : gen_out_col
        assign o_ciphertext[8 * (gr + 4 * gc) +: 8] = state_reg[gr][gc];
      end
    end
  endgenerate

  // Unpack the latched plaintext and apply the initial AddRoundKey.
  wire [7:0] plain_state[0:3][0:3];
  state u_plain_state (
      .i_text(plaintext),
      .state(plain_state)
  );

  wire [127:0] round_key;
  wire key_valid;
  wire key_load = (fsm == IDLE) && i_start;
  wire key_next = (fsm == NEXT_KEY);

  keyexpansion u_keyexpansion (
      .clk(clk),
      .i_reset(i_reset),
      .i_load(key_load),
      .i_key(i_key),
      .i_next(key_next),
      .o_round_key(round_key),
      .o_valid(key_valid)
  );

  wire [7:0] initial_state[0:3][0:3];
  addroundkey u_initial_addroundkey (
      .i_state(plain_state),
      .i_round_key(round_key),
      .o_state(initial_state)
  );

  // One AES round.
  wire [7:0] round_result[0:3][0:3];
  wire round_valid;
  wire cypher_start = (fsm == WAIT_KEY) && key_valid;

  cypher u_cypher (
      .clk(clk),
      .i_reset(i_reset),
      .i_start(cypher_start),
      .i_round(round),
      .i_round_key(round_key),
      .i_state(state_reg),
      .o_state(round_result),
      .o_valid(round_valid)
  );

  always @(posedge clk or negedge i_reset) begin
    if (!i_reset) begin
      fsm <= IDLE;
      round <= 4'd0;
      plaintext <= 128'b0;
      o_valid <= 1'b0;
      for (integer r = 0; r < 4; r = r + 1) begin
        for (integer c = 0; c < 4; c = c + 1) begin
          state_reg[r][c] <= 8'b0;
        end
      end
    end else begin
      o_valid <= 1'b0;

      case (fsm)
        IDLE: begin
          if (i_start) begin
            plaintext <= i_plaintext;
            fsm <= INIT;
          end
        end

        INIT: begin
          for (integer r = 0; r < 4; r = r + 1)
            for (integer c = 0; c < 4; c = c + 1)
              state_reg[r][c] <= initial_state[r][c];
          round <= 4'd1;
          fsm <= NEXT_KEY;
        end

        NEXT_KEY: begin
          // key_next advances key expansion by one round.
          fsm <= WAIT_KEY;
        end

        WAIT_KEY: begin
          if (cypher_start) begin
            fsm <= WAIT_ROUND;
          end
        end

        WAIT_ROUND: begin
          if (round_valid) begin
            for (integer r = 0; r < 4; r = r + 1)
              for (integer c = 0; c < 4; c = c + 1)
                state_reg[r][c] <= round_result[r][c];

            if (round == 4'd10) begin
              o_valid <= 1'b1;
              fsm <= IDLE;
            end else begin
              round <= round + 4'd1;
              fsm <= NEXT_KEY;
            end
          end
        end

        default: fsm <= IDLE;
      endcase
    end
  end
endmodule
