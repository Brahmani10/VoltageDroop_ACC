`timescale 1ns/1ps
// Testbench with three workloads, selected at run time:
//   +MODE=0  bursts (default, same as before)   +MODE=1  sustained load   +MODE=2  resonant stress
//   +VCD=<path>  output file (default sim/activity.vcd)
module tb;
    reg         clk = 0;
    reg         rst = 1;
    reg         burst_en = 0;
    wire [63:0] data;
    integer     cycle = 0;
    integer     mode = 0;
    reg [8*128-1:0] vcdname;

    activity_core dut (.clk(clk), .rst(rst), .burst_en(burst_en), .data(data));

    always #0.5 clk = ~clk;          // 1 GHz clock (1 ns period)

    always @(posedge clk) begin
        cycle <= cycle + 1;
        if (cycle == 5) rst <= 0;
        case (mode)
            // 0: bursts at cycles 300-340, 700-720, 1100-1200, 1500-1510
            0: burst_en <= (cycle >= 300  && cycle < 340)  ||
                           (cycle >= 700  && cycle < 720)  ||
                           (cycle >= 1100 && cycle < 1200) ||
                           (cycle >= 1500 && cycle < 1510);
            // 1: one long sustained burst from cycle 100 to the end (steady load)
            1: burst_en <= (cycle >= 100);
            // 2: on/off every 7 cycles = 14-cycle period (about 71 MHz, the PDN resonance)
            2: burst_en <= ((cycle >= 300 && cycle < 900) || (cycle >= 1300 && cycle < 1600))
                           && ((cycle % 14) < 7);
            default: burst_en <= 0;
        endcase
        if (cycle == 2000) begin
            $display("Simulation finished after %0d cycles (mode %0d)", cycle, mode);
            $finish;
        end
    end

    initial begin
        if (!$value$plusargs("MODE=%d", mode)) mode = 0;
        if (!$value$plusargs("VCD=%s", vcdname)) vcdname = "sim/activity.vcd";
        $dumpfile(vcdname);
        $dumpvars(0, tb);
    end
endmodule