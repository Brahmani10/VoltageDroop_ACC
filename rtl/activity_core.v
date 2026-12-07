// Simple switching-activity core: 64-bit register bank.
// When burst_en = 1 the bank is loaded with pseudo-random data every cycle (high switching).
// When burst_en = 0 it holds its value (low switching).
module activity_core (
    input  wire        clk,
    input  wire        rst,
    input  wire        burst_en,
    output reg  [63:0] data
);
    reg [63:0] lfsr;

    always @(posedge clk) begin
        if (rst) begin
            lfsr <= 64'hACE1_ACE1_ACE1_ACE1;
            data <= 64'd0;
        end else begin
            lfsr <= {lfsr[62:0], lfsr[63] ^ lfsr[62] ^ lfsr[60] ^ lfsr[59]};
            if (burst_en)
                data <= lfsr;
        end
    end
endmodule