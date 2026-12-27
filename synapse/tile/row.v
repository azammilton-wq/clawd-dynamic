// One row of the tile, two-shift version. Each 4-bit weight is P1 + P0, with P1 in {0,4,8} and P0 in {0,1,2,4}, each with its own sign.
// mode 0: MXFP4 doubled to integers 0 1 2 3 4 6 8 12 with a sign bit. mode 1: signed digit -8..7. mode 2: signed digit, code 8 means +8.
// An 8-bit weight is 16*hi + lo with lo in -8..7 (mode 1) and hi in -7..8 (mode 2), held in two neighbouring rows.
// Weights stay put while many tokens pass, so the decoder and the correction constant switch only when weights are loaded.
module dec(input [3:0] c, input [1:0] mode, output reg [6:0] q);               // {n1, eight, four, n0, p4, p2, p1}
  reg s; reg [3:0] m;
  always @* begin
    s = c[3]; m = 0;
    if (mode == 0) case (c[2:0]) 0: m=0; 1: m=1; 2: m=2; 3: m=3; 4: m=4; 5: m=6; 6: m=8; default: m=12; endcase
    else if (mode == 1) m = c[3] ? 4'd0 - c : c; else begin s = c[3] & (c != 8); m = s ? 4'd0 - c : c; end
    case (m) 0: q=7'b0000000; 1: q=7'b0000001; 2: q=7'b0000010; 3: q=7'b0011001; 4: q=7'b0010000; 5: q=7'b0010001; 6: q=7'b0010010; 7: q=7'b0101001; 8: q=7'b0100000; default: q=7'b0100100; endcase
    if (s && m != 0) begin q[6] = |q[5:4]; q[3] = |q[2:0] & ~q[3]; end         // negate both parts
  end
endmodule
module group #(parameter GRP=8, W=15, PLAIN=0)(input lclk, input wclk, input [GRP*4-1:0] c, input [1:0] mode, input [GRP*8-1:0] a, output [W-1:0] y);
  wire [GRP*7-1:0] qd; reg [GRP*4-1:0] nx; reg [GRP*7-1:0] q; reg [W-1:0] k, kn; integer i;
  wire [W*GRP*2-1:0] pp; genvar g;
  generate for (g=0; g<GRP; g=g+1) begin: l
    dec d(nx[4*g+:4], mode, qd[7*g+:7]);
    wire [7:0] x = a[8*g+:8]; wire [6:0] u = q[7*g+:7];
    wire [9:0] p0 = (({10{u[0]}} & {{2{x[7]}},x}) | ({10{u[1]}} & {x[7],x,1'b0}) | ({10{u[2]}} & {x,2'b0})) ^ {10{u[3]}};
    wire [8:0] p1 = (({9{u[4]}} & {x[7],x}) | ({9{u[5]}} & {x,1'b0})) ^ {9{u[6]}};
    assign pp[W*2*g+:W] = {~p0[9], p0[8:0]}; assign pp[W*(2*g+1)+:W] = {~p1[8], p1[7:0], 2'b0};   // top bit flipped: no sign extension
  end endgenerate
  always @* begin kn = 0; for (i=0; i<GRP; i=i+1) kn = kn - 15'd1536 + qd[7*i+3] + {qd[7*i+6], 2'b0}; end
  always @(posedge lclk) nx <= c;                                              // next weights arrive here while the present ones work
  always @(posedge wclk) begin q <= qd; k <= kn; end
  generate if (PLAIN) begin: pl                                                // ordinary multipliers, kept only for comparison
    reg signed [W-1:0] t; reg signed [5:0] v; integer j;
    always @* begin t = 0; for (j=0; j<GRP; j=j+1) begin
      v = (q[7*j+3] ? -$signed({3'b0,q[7*j+:3]}) : $signed({3'b0,q[7*j+:3]})) + (q[7*j+6] ? -$signed({1'b0,q[7*j+4+:2],2'b0}) : $signed({1'b0,q[7*j+4+:2],2'b0}));
      t = t + $signed(a[8*j+:8])*v; end end
    assign y = t; end
  else SUM #(GRP, W) s(pp, k, y); endgenerate
endmodule
module row #(parameter LANES=64, GRP=8, BLK=32, ACC=32, TOK=32, PLAIN=0)
 (input clk, input lclk, input wclk, input [LANES*4-1:0] wcode, input [1:0] mode, input [LANES*8-1:0] a, input [LANES/BLK*4-1:0] sh,
  input [4:0] ri, input [4:0] wi, input we, input zero, output [ACC-1:0] out);
  reg signed [ACC-1:0] acc_out; wire [ACC-1:0] acc_in;
  // stage 1: groups of 8. stage 2: 32 lanes. stage 3: scale. stage 4: 64 lanes. stage 5: running total.
  localparam G=LANES/GRP, B=LANES/BLK, W=15, X=31; wire signed [W-1:0] s1n [0:G-1]; reg signed [W-1:0] s1 [0:G-1];
  reg signed [16:0] s2 [0:B-1]; reg signed [16:0] t [0:B-1]; reg signed [X-1:0] s3 [0:B-1]; reg signed [X:0] s4, f; reg signed [ACC-1:0] ai; reg [B*4-1:0] q1, q2; genvar g; integer i,j;
  generate for (g=0; g<G; g=g+1) begin: m group #(GRP, W, PLAIN) u(lclk, wclk, wcode[4*GRP*g+:4*GRP], mode, a[8*GRP*g+:8*GRP], s1n[g]); always @(posedge clk) s1[g] <= s1n[g]; end endgenerate
  always @* for (i=0; i<B; i=i+1) begin t[i] = 0; for (j=0; j<BLK/GRP; j=j+1) t[i] = t[i] + s1[i*BLK/GRP+j]; end
  always @* begin f = 0; for (i=0; i<B; i=i+1) f = f + s3[i]; end
  always @(posedge clk) begin q1 <= sh; q2 <= q1; ai <= acc_in & {ACC{~zero}}; s4 <= f; acc_out <= ai + s4; for (i=0; i<B; i=i+1) begin s2[i] <= t[i]; s3[i] <= $signed({{(X-17){s2[i][16]}},s2[i]}) <<< q2[4*i+:4]; end end
  store #(TOK, ACC) st(clk, ri, wi, we, acc_out, acc_in); assign out = acc_in;
endmodule
module SUM #(parameter GRP=8, W=15)(input [W*GRP*2-1:0] pp, input [W-1:0] k, output [W-1:0] y);
  generate if (GRP == 4) assign y = k + pp[0*W+:10]+pp[1*W+:11]+pp[2*W+:10]+pp[3*W+:11]+pp[4*W+:10]+pp[5*W+:11]+pp[6*W+:10]+pp[7*W+:11];
  else assign y = k + pp[0*W+:10]+pp[1*W+:11]+pp[2*W+:10]+pp[3*W+:11]+pp[4*W+:10]+pp[5*W+:11]+pp[6*W+:10]+pp[7*W+:11]
    + pp[8*W+:10]+pp[9*W+:11]+pp[10*W+:10]+pp[11*W+:11]+pp[12*W+:10]+pp[13*W+:11]+pp[14*W+:10]+pp[15*W+:11]; endgenerate
endmodule
// Running totals, one word per token. Only the word being written gets a clock edge.
module store #(parameter N=32, W=32)(input clk, input [4:0] ri, input [4:0] wi, input we, input [W-1:0] d, output [W-1:0] y);
  reg [N-1:0] en; reg [4:0] r; reg [W-1:0] m [0:N-1]; genvar g; integer i;
  always @(posedge clk) begin r <= ri; for (i=0; i<N; i=i+1) en[i] <= we & (wi == i); end
  generate for (g=0; g<N; g=g+1) begin: w wire ck = clk | ~en[g]; always @(posedge ck) m[g] <= d; end endgenerate
  assign y = m[r];
endmodule
