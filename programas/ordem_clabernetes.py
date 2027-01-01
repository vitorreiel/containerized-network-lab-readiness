"""Ordem do Clabernetes com toda a folga do medidor contra ela (mediana das 24 criações por máquina). Uso: ordem_clabernetes.py <serie>"""
import sys, statistics as st
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
from degrau import um, FL
if __name__ == '__main__':
    A = defaultdict(list)
    with Pool(3) as p:
        for x in p.imap_unordered(um, map(str, Path(sys.argv[1]).glob('n*/*/serie/[0-9]*.json')), 64):
            if x and x[1] in ('vm', 'metal'): A[x[:3]].append(x[3])
    for c in ('vm', 'metal'):
        r, q = [], []
        for b in sorted({k[0] for k in A}):
            if all(len(A[b, c, f]) == 24 for f in FL):
                hi = lambda f, e: st.median(x[e][0] for x in A[b, c, f]); lo = lambda f, e: st.median(x[e][0]-x[e][1] for x in A[b, c, f])
                r.append(min(lo(f, 'retorno') for f in FL[:3])-hi('c9s', 'retorno')); q.append(lo('c9s', 'pronta')-max(hi(f, 'pronta') for f in FL[:3]))
        print(c, 'pares', len(r), 'ordem mantida', sum(a > 0 and b > 0 for a, b in zip(r, q)), 'menor margem retorno', round(min(r), 3), 'pronta', round(min(q), 3))
