"""Mesma conta de degrau.py nas consultas (R3) e no evento conjunto do Clabernetes. Uso: degrau_consultas.py <serie> <resultados.json>"""
import json, statistics as st, sys
from collections import defaultdict
from pathlib import Path
from degrau import folga, FL
d = Path(sys.argv[1]); A = defaultdict(list)
for p in d.glob('n*/consumo/serie/[0-9]*.json'):
    r = json.loads(p.read_text()); w = defaultdict(list)
    for q in r.get('consultas', []):
        C = q['chamadas']; t = (C[-1]['t1']-C[0]['t0'])/1e9; w[q['modo'], q['vazia']].append((t-sum(folga(c['t1']-c['t0']) for c in C), t, len(C)))
    if len(w) == 4: A[r['topologia'], r['fluxo']].append({k: tuple(st.fmean(x[i] for x in v) for i in range(3)) for k, v in w.items()})
m = lambda v: round(st.median(v), 3)
for t in ('par', 'geant'):
    for f in FL:
        v = A[t, f]; s, g = ('separada', False), ('agrupada', False); print(t, f, len(v), {f'{a}{"_vazia" if z else ""}': (m(x[a, z][0] for x in v), m(x[a, z][1] for x in v), v[0][a, z][2]) for a, z in v[0]}, 'razao entre', m(x[s][0]/x[g][1] for x in v), 'e', m(x[s][1]/x[g][0] for x in v), 'separada mais lenta no pior caso em', sum(x[s][0] > x[g][1] for x in v))
