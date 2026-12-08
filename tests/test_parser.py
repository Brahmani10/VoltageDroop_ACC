import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from vcd_parser import parse_vcd

SAMPLE_VCD = '''$timescale 1ps $end
$scope module tb $end
$scope module dut $end
$var wire 1 ! clk $end
$var wire 4 " cnt [3:0] $end
$upscope $end
$upscope $end
$enddefinitions $end
#0
$dumpvars
0!
b0000 "
$end
#5
1!
b0001 "
#10
0!
#15
1!
b0011 "
'''


class TestVCDParser(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile("w", suffix=".vcd", delete=False)
        self.tmp.write(SAMPLE_VCD)
        self.tmp.close()

    def tearDown(self):
        os.unlink(self.tmp.name)

    def test_returns_cycle_and_toggle_columns(self):
        df = parse_vcd(self.tmp.name)
        self.assertEqual(list(df.columns), ["cycle", "toggles"])
        self.assertEqual(len(df), 2)

    def test_toggle_counts(self):
        df = parse_vcd(self.tmp.name)
        self.assertEqual(df.toggles.tolist(), [1, 1])


if __name__ == "__main__":
    unittest.main()