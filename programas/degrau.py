#!/usr/bin/env python3
"""Quanto da duracao de cada comando pode ser espera do proprio medidor. Popen.wait(prazo) do Python consulta o processo em 1, 3, 7, 15, 31, 63, 113 ms e a cada 50 ms.
O fim verdadeiro esta entre a consulta anterior e a que o viu. folga(d) e essa distancia. Descritivo, feito depois de abrir os resultados. Uso: degrau.py <serie>"""
import json, statistics as st, sys
from bisect import bisect_right
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path
T = [0, 1, 3, 7, 15, 31, 63]+[63+50*i for i in range(1, 8000)]; FL = ('clab', 'kne', 'netlab', 'c9s')
def folga(ns): i = bisect_right(T, ns/1e6)-1; return (T[i]-T[i-1])/1e3 if i > 0 else 0.
def um(p):
    r = json.loads(Path(p).read_text()); M = r['marcos']; b, c = Path(p).parts[-4:-2]
    if 'confirmado' not in M: return None
    C = [r['criar'], *r['chamadas']]; E = {}; h = Counter()
    for k, a, z in (('retorno', 'inicio', 'retorno'), ('configuracao', 'retorno', 'configurado'), ('confirmacao', 'configurado', 'confirmado'), ('pronta', 'inicio', 'confirmado')):
        v = [x for x in C if x['t0'] >= M[a]-1e6 and x['t1'] <= M[z]+1e6]; E[k] = ((M[z]-M[a])/1e9, sum(folga(x['t1']-x['t0']) for x in v), len(v))
        if k == 'configuracao': h.update(str(T[bisect_right(T, (x['t1']-x['t0'])/1e6)-1]) for x in v)
    return b, c, r['fluxo'], E, h
if __name__ == '__main__':
    d = Path(sys.argv[1]); A = defaultdict(list); H = defaultdict(Counter)
    with Pool(3) as pool:
        for x in pool.imap_unordered(um, map(str, d.glob('n*/*/serie/[0-9]*.json')), 64):
            if x and Path(x[0]).name and x[1] in ('vm', 'metal'): A[x[:3]].append(x[3]); H[x[1], x[2]].update(x[4])
    B = sorted({k[0] for k in A}); o = {}
    for f in FL:
        for k in ('retorno', 'configuracao', 'confirmacao', 'pronta'):
            m = {(b, c): tuple(st.median(g(x[k]) for x in A[b, c, f]) for g in (lambda y: y[0], lambda y: y[0]-y[1], lambda y: y[1], lambda y: y[2])) for b in B for c in ('vm', 'metal') if len(A[b, c, f]) == 24}
            V = [b for b in B if (b, 'vm') in m and (b, 'metal') in m]; q = lambda i, c: round(st.median(m[b, c][i] for b in V), 3)
            o[f, k] = dict(n=len(V), comandos=(q(3, 'vm'), q(3, 'metal')), folga_vm=q(2, 'vm'), folga_fis=q(2, 'metal'), dif_medida=round(st.median(m[b, 'metal'][0]-m[b, 'vm'][0] for b in V), 3), dif_min=round(st.median(m[b, 'metal'][1]-m[b, 'vm'][0] for b in V), 3), dif_max=round(st.median(m[b, 'metal'][0]-m[b, 'vm'][1] for b in V), 3), fisica_depois_no_pior_caso=sum(m[b, 'metal'][1] > m[b, 'vm'][0] for b in V)); print(f, k, o[f, k])
    for k, h in sorted(H.items()): print('degraus da configuracao', k, {a: n for a, n in sorted(h.items(), key=lambda x: int(x[0]))})
