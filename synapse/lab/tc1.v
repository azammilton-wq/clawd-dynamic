// Test chip 1: rows from tile/row.v with their own pattern memory, so they run at full speed while the lab talks to the chip slowly.
// Two-shift rows and ordinary-multiplier rows sit side by side; each kind has its own supply pin on the real chip, so their power is measured apart.
// Serial frame, 48 bits, first bit first: {op[3:0], addr[11:0], data[31:0]}, taken when sen falls. A read answers in the next frame.
// op 1: signals, addr {word of the test set[6:0], 32-bit part[3:0]}   op 2: weights, addr {row[5:0], block[1:0], part[2:0]}   op 3: scales, addr word
// op 4: setup {gap[31:24], mode[17:16], passes[15:0]}   op 5: rows switched on, one bit each, 32 rows at most   op 6: go   op 7: read total, addr {row[5:0], token[4:0]}
// op 8: read bad passes of row addr   op 9: read {running, passes done}
// Self check: every pass repeats the same sums, so a pass whose signature differs from the one before contains an error. No host is needed at speed.
module tc1 #(parameter ROWS=28, PLAIN=4, B=4, T=32)(input clk, input rst, input sck, input sin, input sen, output sout, output busy);
  localparam N=B*T, NR=ROWS+PLAIN;
  reg [7:0] S[0:N-1]; reg [47:0] sr; reg [NR-1:0] on; reg [1:0] mode; reg [15:0] passes; reg [7:0] gap; reg go;
  assign sout = sr[47]; wire [3:0] op = sr[47:44]; wire [11:0] ad = sr[43:32]; wire [31:0] d = sr[31:0];
  wire [31:0] tot [0:NR-1]; wire [15:0] bad [0:NR-1]; reg [15:0] done; reg [6:0] c;
  // serial side, slow clock. Rows are stopped while it writes, so the two clocks never meet on live data.
  reg sl; always @(posedge sck or posedge rst) if (rst) begin sr <= 0; sl <= 0; on <= 0; mode <= 0; passes <= 0; gap <= 0; go <= 0; end else begin
    sl <= sen; if (sen) sr <= {sr[46:0], sin};
    else if (sl) case (op)
      3: S[ad[6:0]] <= d[7:0];
      4: begin passes <= d[15:0]; mode <= d[17:16]; gap <= d[31:24]; end  5: on <= d[NR-1:0];  6: go <= ~go;
      7: sr <= {tot[ad[10:5]], 16'b0};  8: sr <= {16'b0, bad[ad[5:0]], 16'b0};  9: sr <= {15'b0, busy, done, 16'b0}; default: ; endcase
  end
  // pattern memories in banks of 32 bits, the shape of small memory blocks
  wire wr = ~sen & sl; genvar k; wire [511:0] aq; generate for (k=0; k<16; k=k+1) begin: am reg [31:0] M[0:N-1]; always @(posedge sck) if (wr && op == 1 && ad[3:0] == k) M[ad[10:4]] <= d; assign aq[32*k+:32] = M[c]; end endgenerate
  // sequencer, fast clock. c counts the clock edge that comes next.
  reg [1:0] g; reg gl; reg [2:0] st; reg [7:0] w; reg [511:0] a; reg [7:0] sh; reg [4:0] ri, wi; reg we, zero, cmp, mark, first, seen; reg [2:0] tail;
  assign busy = st != 0; wire run = st == 3; wire [4:0] t = c[4:0]; wire [6:0] cz = c - 7'd3, cw = c - 7'd4; reg [1:0] blk; reg warm;
  always @(posedge clk or posedge rst) if (rst) begin g <= 0; gl <= 0; st <= 0; c <= 0; w <= 0; done <= 0; we <= 0; zero <= 1; cmp <= 0; mark <= 0; first <= 1; seen <= 0; tail <= 0; blk <= 0; warm <= 0; ri <= 0; wi <= 0; a <= 0; sh <= 0; end else begin
    g <= {g[0], go}; gl <= g[1]; cmp <= 0; mark <= 0;
    case (st)
      0: begin we <= 0; if (gl != g[1]) begin st <= 1; w <= 0; done <= 0; first <= 1; seen <= 0; blk <= 0; end else begin ri <= sr_ri; zero <= 1; end end
      1: begin w <= w + 1; if (w == 7) begin st <= 3; c <= 0; warm <= 0; tail <= 0; end end                 // first weights go in, pipeline settles
      3: begin
        a <= aq; sh <= S[c]; ri <= t - 5'd2; wi <= t - 5'd4; zero <= warm ? (cz < T) : (c < T + 3); we <= tail ? (tail <= 4) : (warm | c >= 4);
        if (t == 1) blk <= c[6:5] + 2'd1;
        if (tail == 0) begin c <= c + 1; if (c == N-1) begin warm <= 1; if (done + 1 >= passes || gap != 0) tail <= 1; else done <= done + 1; end if (c == T + 4) begin seen <= 1; mark <= 1; cmp <= seen; end end
        else begin tail <= tail + 1; c <= c + 1; if (tail == 7) begin done <= done + 1; we <= 0; w <= 0; st <= (done + 1 >= passes) ? 0 : 4; end end end
      4: begin we <= 0; w <= w + 1; if (w == gap) begin st <= 1; w <= 0; blk <= 0; end end                   // rest between bursts: shakes the supply
      default: st <= 0; endcase
    if (cmp) first <= 0;
  end
  // read-out: token address comes from the serial word while the rows are stopped
  wire [4:0] sr_ri = ad[4:0];
  reg le, we_; always @* if (!clk) begin le = (st == 1 && w == 3) | (run && tail == 0 && t == 2); we_ = run && t == 0 && (tail == 0 || tail == 1); end   // clock gates, open only while clk is low
  wire lclk = clk & le, wclk = clk & we_; genvar r;
  generate for (r=0; r<NR; r=r+1) begin: x
    wire [255:0] wq; for (k=0; k<8; k=k+1) begin: wm reg [31:0] M[0:B-1]; always @(posedge sck) if (wr && op == 2 && ad[10:5] == r && ad[2:0] == k) M[ad[4:3]] <= d; assign wq[32*k+:32] = M[blk]; end
    reg en; always @* if (!clk) en = on[r]; wire ck = clk & en; wire [31:0] o; reg [31:0] m, keep; reg [15:0] nb; assign tot[r] = o; assign bad[r] = nb;
    row #(.PLAIN(r >= ROWS)) u(.clk(ck), .lclk(lclk & en), .wclk(wclk & en), .wcode(wq), .mode(mode), .a(a), .sh(sh), .ri(ri), .wi(wi), .we(we), .zero(zero), .out(o));
    // signature of every running total. A pass is judged only after the next pass has read its last totals, so errors in the last block count too.
    // The final pass has no successor: the lab reads its totals out and compares them.
    reg run1; always @(posedge clk or posedge rst) if (rst) run1 <= 0; else run1 <= run; wire use_ = run & run1 & (~zero | seen); always @(posedge clk or posedge rst) if (rst) begin m <= 0; keep <= 0; nb <= 0; end
      else if (st == 0 && gl != g[1]) begin m <= 0; nb <= 0; end
      else if (mark) begin m <= 0; keep <= m; if (cmp && !first && en && keep != m) nb <= nb + 1; end
      else if (use_) m <= {m[30:0], m[31] ^ m[21] ^ m[1] ^ m[0]} ^ o;
  end endgenerate
endmodule
