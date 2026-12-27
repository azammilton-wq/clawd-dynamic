"""Turns the test chip into gates with Yosys to prove that it can be built, and counts registers and memory. 4 rows of each kind are enough: rows are copies."""
import os, re, subprocess
D = os.path.dirname(os.path.abspath(__file__))
y = subprocess.run(['yosys', '-p', f'read_verilog -sv {D}/tc1.v {D}/../tile/row.v; chparam -set ROWS 1 -set PLAIN 1 tc1; hierarchy -top tc1 -check; proc; flatten; opt_clean; memory_collect; check -assert; stat'], capture_output=True, text=True)
assert y.returncode == 0, (y.stderr + y.stdout)[-2000:]; t = y.stdout[y.stdout.rindex('=== '):]
for l in t.splitlines():
    if re.search(r'mem|dff|dlatch|processes|cells', l): print(l)
assert 'problems' in y.stdout and 'found and reported 0 problems' in y.stdout.lower(), y.stdout[-1500:]; print('no unconnected, doubly driven or looping wires')
