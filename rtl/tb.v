`timescale 1ns/1ps
// Testbench: runs 2000 cycles with bursts of high activity, writes sim/activity.vcd
module tb;
    reg         clk = 0;
    reg         rst = 1;
    reg         burst_en = 0;
    wire [63:0] data;
    integer     cycle = 0;

    activity_core dut (.clk(clk), .rst(rst), .burst_en(burst_en), .data(data));

    always #0.5 clk = ~clk;          // 1 GHz clock (1 ns period)

    always @(posedge clk) begin
        cycle <= cycle + 1;
        if (cycle == 5) rst <= 0;
        // bursts of high activity at cycles 300-340, 700-720, 1100-1200, 1500-1510
        burst_en <= (cycle >= 300  && cycle < 340)  ||
                    (cycle >= 700  && cycle < 720)  ||
                    (cycle >= 1100 && cycle < 1200) ||
                    (cycle >= 1500 && cycle < 1510);
        if (cycle == 2000) begin
            $display("Simulation finished after %0d cycles", cycle);
            $finish;
        end
    end

    initial begin
        $dumpfile("sim/activity.vcd");
        $dumpvars(0, tb);
    end
endmodule