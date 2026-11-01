"""Preflight the actual Windows simultaneous-tree counter before timed pairs."""
import subprocess
import sys

from composition_benchmark import ProcessMemory
from composition_inventory import OUT, freeze_json

counter = ProcessMemory()
baseline, children = counter.read()
assert children == 0
process = subprocess.Popen([sys.executable, '-B', '-c',
    "payload = bytearray(32*1024*1024); payload[::4096] = b'x'*(len(payload)//4096); print('ready', flush=True); input()"],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
try:
    assert process.stdout.readline().strip() == b'ready'
    peak, children = counter.read()
    print({'parent_rss': baseline, 'simultaneous_rss': peak, 'children': children}, flush=True)
    assert process.pid in counter.last_owned and children >= 1 and peak-baseline >= 32*1024*1024
finally:
    process.communicate(input=b'\n', timeout=15)
freeze_json(OUT/'memory-probe.json', {'parent_rss': baseline, 'simultaneous_parent_child_rss': peak,
    'owned_children': children, 'child_allocated_bytes': 32*1024*1024, 'status': 'passed'})
print('simultaneous process-tree RSS preflight passed', flush=True)
