"""Collects meshes per node and material."""
from meshlib import join
from collections import defaultdict


class Parts:
    def __init__(s): s.d = defaultdict(lambda: defaultdict(list)); s.origin = {}
    def add(s, node, mat, *ms, both=False):
        for m in ms:
            if m is None or not len(m.T): continue
            m = m.nrm()
            s.d[node][mat].append(m)
            if both: s.d[node][mat].append(m.mirror())
    def merged(s): return {n: {k: join(v) for k, v in mm.items()} for n, mm in s.d.items()}
    def count(s): return {n: {k: sum(len(m.T) for m in v) for k, v in mm.items()} for n, mm in s.d.items()}
