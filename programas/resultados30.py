#!/usr/bin/env python3
"""Resultados descritivos do P34 (R1 a R5 e cobertura) e as contagens dos seis testes, das 30 duplas.

Uso: resultados30.py <pasta fase2 dos programas> <pasta da serie> <pasta de saida>

Nada abre antes de serie30.analisar passar: 30 duplas conferidas, extras encerradas e auditoria desta versao dos dados. A conta dos testes e a dela.
Aqui so se descreve, com os leitores da coleta: relogio.tempos, defeitos.julgar, consumo.julgar/duracoes e, para CPU e memoria, scripts/analisar.py.

- Valor de uma dupla: mediana das 24 criacoes. Falta ou estouro entram como [minimo, infinito), e a mediana so e valor quando os dois limites coincidem.
- Entre duplas: mediana e quartis das duplas com valor, com o numero delas. Nenhuma lacuna e preenchida.
- R2: etapas de cada tentativa, mediana na dupla e fisica menos virtual dentro da dupla.
- R3: cada modo passa duas vezes por criacao; vale a media das duas. A passagem percorre todos os nos.
- R4: CPU do inicio a rede pronta, menos a base de 10 s, e maior aumento de memoria nesse trecho, so com janela completa.
"""
import importlib.util, json, math, statistics as st, sys
from collections import Counter, defaultdict
from pathlib import Path
INF = math.inf
NOME = dict(clab='Containerlab', kne='KNE', netlab='netlab', c9s='Clabernetes'); FL = list(NOME); MAQ = ('vm', 'metal')
ETAPAS = ('retorno', 'configuracao', 'confirmacao', 'pronta'); REDES = (('par', '2 roteadores'), ('geant', '22 roteadores'))
ESTADOS = [('par', 'healthy', 'eBGP, sem defeito'), ('par', 'peer_as', 'eBGP, AS incorreto'), ('par', 'missing_b', 'eBGP, sem anúncio de B'), ('par', 'missing_a', 'eBGP, sem anúncio de A'),
           ('tri', 'healthy', 'OSPF, sem defeito'), ('tri', 'withdraw_b', 'OSPF, sem anúncio de B'), ('tri', 'withdraw_a', 'OSPF, sem anúncio de A'), ('tri', 'no_forward_c', 'OSPF, C sem encaminhamento')]
SINAIS = dict(par=('sessão', 'rota', 'ping'), tri=('ida', 'volta', 'ping'))

def mediana24(v, n=24):
    """(menor, maior) mediana possivel de n valores dados como intervalos. O que falta e [0, infinito)."""
    v = list(v)+[(0, INF)]*(n-len(v)); assert len(v) == n; m = lambda i: sum(sorted(x[i] for x in v)[n//2-1:n//2+1])/2; return m(0), m(1)
def valor(x): return x[0] if x[0] == x[1] else None
def resumo(v):
    v = [x for x in v if x is not None]
    if not v: return dict(n=0, mediana=None, q1=None, q3=None, minimo=None, maximo=None)
    q = st.quantiles(v, n=4, method='inclusive') if len(v) > 1 else [v[0]]*3; return dict(n=len(v), mediana=st.median(v), q1=q[0], q3=q[2], minimo=min(v), maximo=max(v))

def etapas(r, t):
    """Retorno, configuracao, confirmacao e total de uma tentativa, em s, como intervalos. Etapa que nao terminou no prazo nao tem valor."""
    M = r['marcos']; d = lambda a, b: ((M[b]-M[a])/1e9,)*2 if a in M and b in M else (0, INF); s = lambda x: (x[0]/1e9, x[1]/1e9) if x else (0, INF)
    return dict(retorno=s(t['retorno']), configuracao=d('retorno', 'configurado'), confirmacao=d('configurado', 'confirmado'), pronta=s(t['pronto']))

def consumo(p, r, C):
    """(CPU em s, memoria em MiB) do inicio a rede pronta, ou None onde a janela nao esta completa. Mesma base e mesmo corte de analisar.medir."""
    m = r['marcos']; a, _, _ = C.ler(p.with_suffix('.csv'))
    if not a: return None, None
    t, cpu, mem = ([x[k] for x in a] for k in ('t', 'cpu', 'mem')); ini = m['inicio']; b0, b1 = max(m['base0'], t[0]), min(ini, t[-1]); antes = [v for q, v in zip(t, mem) if b0 <= q < ini]
    if b1 <= b0 or not antes: return None, None
    taxa = (C.em(t, cpu, b1)-C.em(t, cpu, b0))/((b1-b0)/1e9); base = st.median(antes); ok = t[-1] >= ini and not C.intervalo(t, cpu, mem, m['base0'], ini, 0, 0)['lacunas']
    x = C.intervalo(t, cpu, mem, ini, m['pronto'], taxa, base, ok); return x['cpu_s'], x['mem_pico_mib']

def medir(pasta, S, C):
    testes = S.analisar(pasta); o = S.ler(pasta); B = S.admitidas(o); R, D, U, n = S.R, S.D, S.U, o['rodadas']  # a primeira linha e o portao
    E = {}; sit = Counter(); regs = Counter()
    for b in B:
        for c in MAQ:
            g = defaultdict(lambda: defaultdict(list))
            for p in sorted((pasta/b/c/'serie').glob('[0-9]*.json')):
                r = json.loads(p.read_text()); t = R.tempos(r); sit[c, r['fluxo'], t['situacao']] += 1; regs[b, c, r['fluxo']] += 1; x = etapas(r, t)
                [g[r['fluxo']][k].append(v) for k, v in x.items()]; g[r['fluxo']]['espera'].append((x['pronta'][0]-x['retorno'][0],)*2 if x['pronta'][0] == x['pronta'][1] and x['retorno'][0] == x['retorno'][1] else (0, INF))
            for f in FL: E[b, c, f] = {k: valor(mediana24(g[f][k], n)) for k in ETAPAS+('espera',)}
    r1 = {f: {c: {k: resumo(E[b, c, f][k] for b in B) for k in ETAPAS+('espera',)} for c in MAQ} for f in FL}
    dif = lambda b, f, k: None if None in (x := (E[b, 'metal', f][k], E[b, 'vm', f][k])) else x[0]-x[1]
    r2 = {f: {k: resumo(dif(b, f, k) for b in B) | dict(duplas=[dif(b, f, k) for b in B]) for k in ETAPAS} for f in FL}
    def ordem(c, k, melhor):
        """Em quantas duplas cada ferramenta foi a primeira, ou a ultima, entre as que tem as quatro medianas."""
        V = [{f: E[b, c, f][k] for f in FL} for b in B]; V = [v for v in V if None not in v.values()]; return dict(duplas=len(V), **Counter(f for v in V for f in FL if v[f] == melhor(v.values())))
    posicao = {c: dict(primeira_a_retornar=ordem(c, 'retorno', min), ultima_a_ficar_pronta=ordem(c, 'pronta', max), primeira_a_ficar_pronta=ordem(c, 'pronta', min)) for c in MAQ}
    dj, dc, dv = Counter(), Counter(), defaultdict(Counter); q3, q4, cj = defaultdict(list), defaultdict(list), Counter()
    for b in B:
        for p in sorted((pasta/b/'defeitos/serie').glob('[0-9]*.json')):
            r = json.loads(p.read_text()); s, v, _ = D.julgar(r); k = r['topologia'], r['estado'], r['fluxo']; dj[(*k, s)] += 1
            if s == 'lida': dv[k][tuple(v)] += 1; dc[k] += tuple(v) == tuple(D.ESTADOS[k[0]][k[1]])
        for p in sorted((pasta/b/'consumo/serie').glob('[0-9]*.json')):
            r = json.loads(p.read_text()); s, _ = U.julgar(r); k = r['topologia'], r['fluxo']; cj[(*k, s)] += 1
            if s != 'aprovada': continue
            w = {f'{m}{"_vazia" if z else ""}': 1000*st.fmean(x) for (m, z), x in U.duracoes(r).items()}; w |= dict(razao=w['separada']/w['agrupada'], so_perguntas_separada=w['separada']-w['separada_vazia'], so_perguntas_agrupada=w['agrupada']-w['agrupada_vazia'])
            q3[k].append(w); q4[k].append(consumo(p, r, C))
    r3 = {f'{t}/{f}': {m: resumo(w[m] for w in q3[t, f]) for m in ('separada', 'agrupada', 'separada_vazia', 'agrupada_vazia', 'razao', 'so_perguntas_separada', 'so_perguntas_agrupada')} for t, _ in REDES for f in FL}
    r4 = {f'{t}/{f}': dict(cpu_s=resumo(x[0] for x in q4[t, f]), mem_mib=resumo(x[1] for x in q4[t, f])) for t, _ in REDES for f in FL}
    r5 = {f'{t}/{e}/{f}': dict(coincidentes=dc[t, e, f], lidas=sum(dv[t, e, f].values()), esperado=list(D.ESTADOS[t][e]), vetores={str(v): z for v, z in dv[t, e, f].items()}, situacoes={k[3]: z for k, z in dj.items() if k[:3] == (t, e, f)}) for t, e, _ in ESTADOS for f in FL}
    x = json.loads(S.lado(pasta, 'extras.json').read_text())
    cob = {f: dict(duplas_completas=sum(all(regs[b, c, f] == n for c in MAQ) for b in B), fora_do_prazo=sum(z for k, z in sit.items() if k[1] == f and k[2] == 'censura'), situacoes={f'{k[0]}/{k[2]}': z for k, z in sit.items() if k[1] == f},
                   defeitos=sum(z for k, z in dj.items() if k[2] == f and k[3] != 'interrompida'), consumo=sum(z for k, z in cj.items() if k[1] == f and k[2] != 'interrompida'), consumo_situacoes={f'{k[0]}/{k[2]}': z for k, z in cj.items() if k[1] == f}) for f in FL}
    return dict(duplas=len(B), rodadas=n, testes=testes, r1=r1, r2=r2, posicao=posicao, r3=r3, r4=r4, r5=r5, cobertura=cob, extras=dict(motivo=x.get('motivo'), duplas=x.get('extras')))

# ---------------------------------------------------------------- tabelas
def num(x, c=1):
    if x is None: return '--'
    s = f'{abs(x):.{c}f}'; i, _, d = s.partition('.'); i = f'{int(i):,}'.replace(',', '.'); return ('$-$' if x < 0 and float(s) else '')+i+(','+d if d else '')
def mq(r, c=1): return f"{num(r['mediana'], c)} ({num(r['q1'], c)} a {num(r['q3'], c)})" if r['n'] else '--'
def cabeca(x):
    """Titulo de coluna em negrito; a barra quebra a linha."""
    v = [rf'\textbf{{{y}}}' for y in x.split('|')]; return v[0] if len(v) == 1 else r'\shortstack{\rule{0pt}{2.2ex}'+r'\\'.join(v)+'}'
def tabela(colunas, cab, linhas, nota=None, tam=r'\small'):
    return '\n'.join([tam, rf'\begin{{tabular}}{{{colunas}}}', r'\hline\hline', ' & '.join(cabeca(x) for x in cab)+r' \\', r'\hline', *(x if x == r'\hline' else ' & '.join(x)+r' \\' for x in linhas), r'\hline\hline', r'\end{tabular}']+([rf'\notatabela{{{nota}}}'] if nota else []))+'\n'
def faixa(v): v = sorted(set(v)); return str(v[0]) if len(v) == 1 else f'{v[0]} a {v[-1]}'

def tabelas(o):
    T = {}; r1, r3, r4 = o['r1'], o['r3'], o['r4']; n = lambda c: faixa(r1[f][c][k]['n'] for f in FL for k in ('retorno', 'pronta'))
    T['r1'] = tabela('lcccc', ['Ferramenta', 'Retorno, virtual (s)', 'Pronta, virtual (s)', 'Retorno, física (s)', 'Pronta, física (s)'], [[NOME[f], *(mq(r1[f][c][k]) for c in MAQ for k in ('retorno', 'pronta'))] for f in FL],
        f'Mediana entre os pares com medida completa ({n("vm")} na máquina virtual e {n("metal")} na física) e, entre parênteses, primeiro e terceiro quartis.', r'\footnotesize')
    t = o['testes']; dec = lambda k, minimo: 'não' if not t[k]['decide'] else 'sim' if minimo == 22 else 'física antes' if t[k]['contra'] > t[k]['a_favor'] else 'virtual antes'
    # nos quatro primeiros o sinal +1 do teste assinado e 'fisica mais lenta'; nos dois do Clabernetes so existem 'ocorreu' e o resto
    L = [[NOME[f], str(t[k]['contra']), str(t[k]['a_favor']), str(t[k]['sem_sinal']), '23', dec(k, 23)] for f, k in zip(FL, ('containerlab', 'kne', 'netlab', 'clabernetes'))]
    T['testes'] = tabela('lccccc', ['Ferramenta', 'Física antes', 'Virtual antes', 'Sem sinal', 'Mínimo', 'Decisão'], L)
    T['conjunto'] = tabela('lcccc', ['Máquina', 'Retorna primeiro e|fica pronto por último', 'Demais pares', 'Mínimo', 'Confirmado'], [[m, str(t[k]['a_favor']), str(t[k]['contra']+t[k]['sem_sinal']), '22', dec(k, 22)] for m, k in (('Virtual', 'vm'), ('Física', 'metal'))],
        'Os demais pares reúnem os que não mostraram o comportamento e os que ficaram sem medida completa.')
    L = []
    for i, (q, nome) in enumerate(REDES): L += [r'\hline']*(i > 0)+[[nome if j == 0 else '', NOME[f], *(mq(r3[f'{q}/{f}'][m], 0) for m in ('separada', 'agrupada', 'separada_vazia', 'agrupada_vazia'))] for j, f in enumerate(FL)]
    T['r3'] = tabela('llcccc', ['Rede', 'Ferramenta', 'Perguntas|separadas (ms)', 'Perguntas|agrupadas (ms)', 'Entradas separadas,|sem perguntas (ms)', 'Entrada agrupada,|sem perguntas (ms)'], L, f'Mediana de {faixa(r3[k]["separada"]["n"] for k in r3)} criações, com quartis. Cada valor cobre uma passagem por todos os roteadores.', r'\scriptsize')
    T['r4'] = tabela('lcccc', ['Ferramenta', 'CPU, 2|roteadores (s)', 'Memória, 2|roteadores (MiB)', 'CPU, 22|roteadores (s)', 'Memória, 22|roteadores (MiB)'], [[NOME[f], *(mq(r4[f'{q}/{f}'][m], c) for q, _ in REDES for m, c in (('cpu_s', 1), ('mem_mib', 0)))] for f in FL],
        f'Mediana de {faixa(r4[k][m]["n"] for k in r4 for m in r4[k])} criações, com quartis. CPU acumulada da criação até a rede pronta e pico de memória acima do nível anterior à criação.', r'\scriptsize')
    sin = lambda q, e: ', '.join(s for s, v in zip(SINAIS[q], o['r5'][f'{q}/{e}/clab']['esperado']) if v) or 'nenhum'
    T['r5'] = tabela('llcccc', ['Estado', 'Sinais positivos|esperados', *NOME.values()], [x for i, (q, e, nome) in enumerate(ESTADOS) for x in [r'\hline']*(i == 4)+[[nome, sin(q, e), *(f"{o['r5'][f'{q}/{e}/{f}']['coincidentes']}/{o['r5'][f'{q}/{e}/{f}']['lidas']}" for f in FL)]]], 'Criações com os sinais previstos sobre criações lidas. AS é o sistema autônomo, e ida e volta são as rotas nos dois sentidos.', r'\footnotesize')
    k = o['cobertura']; T['cobertura'] = tabela('lcccc', ['Ferramenta', 'Pares|completos', 'Criações fora|do prazo', 'Criações do estudo|de defeitos', 'Criações do estudo|de consumo'], [[NOME[f], *(num(k[f][m], 0) for m in ('duplas_completas', 'fora_do_prazo', 'defeitos', 'consumo'))] for f in FL],
        'Previstos por ferramenta: 30 pares, 240 criações nos estados com e sem defeito e 60 criações de consumo.')
    return T

def figura(o):
    """Fisica menos virtual por etapa. Um quadro por ferramenta, todos na mesma escala; ponto claro e cada par, marca e barra sao mediana e quartis."""
    V = [v for f in FL for k in ETAPAS for v in o['r2'][f][k]['duplas'] if v is not None]; a, b = min(V+[0]), max(V+[0]); g = .06*(b-a or 1); rot = ('Retorno', 'Configuração', 'Confirmação', 'Total'); P = lambda x: f'{x:.4f}'
    L = [r'\begin{tikzpicture}', r'\begin{groupplot}[group style={group size=4 by 1, horizontal sep=7pt, yticklabels at=edge left}, width=0.30\linewidth, height=4.6cm, ymin=0.4, ymax=4.6, ytick={1,2,3,4}, yticklabels={%s}, y tick label style={font=\footnotesize}, x tick label style={font=\scriptsize, /pgf/number format/use comma}, title style={font=\footnotesize\bfseries, yshift=-4pt}, xmin=%s, xmax=%s, xmajorgrids, grid style={black!12}, axis line style={black!60}, tick style={black!60}]' % (','.join(reversed(rot)), P(a-g), P(b+g))]
    for f in FL:
        L += [rf'\nextgroupplot[title={{{NOME[f]}}}]', r'\draw[black!55, densely dashed] (axis cs:0,0.4) -- (axis cs:0,4.6);']
        for i, k in enumerate(ETAPAS):
            y = 4-i; r = o['r2'][f][k]; v = [x for x in r['duplas'] if x is not None]
            if not v: continue
            L += [r'\addplot[only marks, mark=*, mark size=0.9pt, corPar] coordinates {'+' '.join(f'({P(x)},{y+.22+.10*((j*7)%5-2)/2:.3f})' for j, x in enumerate(v))+'};',
                  rf'\draw[corMediana, line width=1.1pt] (axis cs:{P(r["q1"])},{y-.16}) -- (axis cs:{P(r["q3"])},{y-.16});', rf'\addplot[only marks, mark=diamond*, mark size=2.4pt, corMediana] coordinates {{({P(r["mediana"])},{y-.16})}};']
    return '\n'.join(L+[r'\end{groupplot}', r'\node[font=\footnotesize, anchor=north] at ($(group c1r1.south west)!0.5!(group c4r1.south east)+(0,-12pt)$) {Física menos virtual (s)};', r'\end{tikzpicture}'])+'\n'

def carrega(fase2):
    F = Path(fase2).resolve(); sys.path[:0] = [str(F), str(F.parent/'scripts')]; import serie30 as S
    s = importlib.util.spec_from_file_location('p34_consumo_csv', F.parent/'scripts/analisar.py'); C = importlib.util.module_from_spec(s); s.loader.exec_module(C); return S, C
def escreve(o, saida):
    saida = Path(saida); saida.mkdir(parents=True, exist_ok=True); (saida/'resultados.json').write_text(json.dumps(o, indent=1, ensure_ascii=False))
    [(saida/f'{k}.tex').write_text(v) for k, v in tabelas(o).items()]; (saida/'etapas.tex').write_text(figura(o))
if __name__ == '__main__':
    if len(sys.argv) != 4: raise SystemExit(__doc__)
    S, C = carrega(sys.argv[1]); o = medir(Path(sys.argv[2]), S, C); escreve(o, sys.argv[3]); print('gravado em', sys.argv[3])
