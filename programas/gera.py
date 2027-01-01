#!/usr/bin/env python3
"""Tabelas e grafico do P34 a partir de resultados.json. Uso: gera.py resultados.json pasta_do_artigo skill"""
import json, sys
from pathlib import Path
R = json.load(open(sys.argv[1])); O = Path(sys.argv[2]); sys.path.insert(0, sys.argv[3]+'/scripts')
F = dict(clab='Containerlab', kne='KNE', netlab='netlab', c9s='Clabernetes')
def n(x, c):
    s = f'{x:,.{c}f}'; return s.replace(',', '_').replace('.', ',').replace('_', '.')
def q(d, c, esc=1): return f"{n(d['mediana']/esc, c)} ({n(d['q1']/esc, c)} a {n(d['q3']/esc, c)})"
def tab(nome, col, cab, lin): (O/'tab'/nome).write_text('\\begin{tabular}{%s}\n\\hline\\hline\n%s \\\\\n\\hline\n%s\n\\hline\\hline\n\\end{tabular}\n' % (col, ' & '.join(cab), '\n'.join(' & '.join(l)+' \\\\' if isinstance(l, list) else l for l in lin)))
b = lambda s: '\\textbf{%s}' % s
d2 = lambda a, c: '\\shortstack{\\rule{0pt}{2.2ex}%s\\\\%s}' % (b(a), b(c))
# retorno, prontidao e espera entre os dois
L = []
for m, rot in (('vm', 'Virtual'), ('metal', 'Física')):
    for i, f in enumerate(F):
        r = R['r1'][f][m]; L.append([rot if i == 0 else '', F[f], q(r['retorno'], 2), q(r['pronta'], 1), q(r['espera'], 1)])
    if m == 'vm': L.append('\\hline')
tab('tempos.tex', 'llccc', [b('Máquina'), b('Ferramenta'), b('Retorno (s)'), b('Rede pronta (s)'), b('Espera após o retorno (s)')], L)
# seis testes
T = R['testes']; L = []
for f, k in (('clab', 'containerlab'), ('kne', 'kne'), ('netlab', 'netlab'), ('c9s', 'clabernetes')):
    t = T[k]; L.append([f'{F[f]}, tempo registrado maior na física', str(t['a_favor']), str(t['contra']), str(t['sem_sinal']), '23'])
for k, rot in (('vm', 'virtual'), ('metal', 'física')):
    t = T[k]; L.append([f'Clabernetes retorna primeiro e fica pronto por último, {rot}', str(t['a_favor']), str(t['contra']), str(t['sem_sinal']), '22'])
assert all(sum(map(int, l[1:4])) == 30 for l in L)
tab('testes.tex', 'lcccc', [b('Comparação'), b('A favor'), b('Contra'), b('Sem sinal'), b('Mínimo')], L)
# consultas
L = []
for t, rot in (('par', '2 roteadores'), ('geant', '22 roteadores')):
    for i, f in enumerate(F):
        r = R['r3'][f'{t}/{f}']; L.append([rot if i == 0 else '', F[f]]+[n(r[k]['mediana']/1000, 2) for k in ('separada', 'agrupada', 'separada_vazia', 'agrupada_vazia')])
    if t == 'par': L.append('\\hline')
tab('consultas.tex', 'llcccc', [b('Rede'), b('Ferramenta'), d2('Consultas', 'separadas (s)'), d2('Consultas', 'agrupadas (s)'), d2('Três entradas', 'vazias (s)'), d2('Uma entrada', 'vazia (s)')], L)
# consumo
L = [[F[f]]+[q(R['r4'][f'{t}/{f}'][k], c) for t in ('par', 'geant') for k, c in (('cpu_s', 1), ('mem_mib', 0))] for f in F]
tab('consumo.tex', 'lcccc', [b('Ferramenta'), d2('CPU (s),', '2 roteadores'), d2('Memória (MiB),', '2 roteadores'), d2('CPU (s),', '22 roteadores'), d2('Memória (MiB),', '22 roteadores')], L)
# grafico das etapas
from grafico_lab import CORES, estilo, plt, salvar
estilo(); fig, E = plt.subplots(1, 2, figsize=(15/2.54, 6.5/2.54)); fig.subplots_adjust(left=.085, right=.992, bottom=.245, top=.795, wspace=.25)
for ax, (m, rot) in zip(E, (('vm', 'Máquina virtual'), ('metal', 'Máquina física'))):
    ax.set_ylim(0, 22); ax.set_yticks(range(0, 21, 5)); base = [0]*4
    for k, leg, cor in (('retorno', 'Retorno', ('#0F4378', '#0B3358')), ('configuracao', 'Configuração', CORES['laranja']), ('confirmacao', 'Confirmação', ('#0E9384', CORES['verde'][1]))):
        v = [R['r1'][f][m][k]['mediana'] for f in F]; ax.bar(range(4), v, .62, bottom=base, color=cor[0], edgecolor=cor[1], linewidth=.8, label=leg); base = [a+c for a, c in zip(base, v)]
    ax.text(2.05, 10.35, f"Retorno\n{n(R['r1']['c9s'][m]['retorno']['mediana'], 2)} s", ha='center', va='bottom', fontsize=8)
    ax.annotate('', xy=(2.68, .06), xytext=(2.34, 9.9), arrowprops=dict(arrowstyle='-|>', lw=.8, color='#0B3358', shrinkA=0, shrinkB=0))
    print(m, [round(a-R['r1'][f][m]['pronta']['mediana'], 3) for a, f in zip(base, F)])
    ax.set_xticks(range(4), ['Container-\nlab', 'KNE', 'netlab', 'Claber-\nnetes']); ax.tick_params(axis='x', length=0); ax.set_title(rot); ax.set_xlabel('Ferramenta'); ax.set_ylabel('Tempo (s)')
fig.legend(*E[0].get_legend_handles_labels(), loc='upper center', ncol=3, frameon=False, fontsize=9, bbox_to_anchor=(.54, 1.0))
salvar(fig, O/'fig'/'etapas.pdf')
# numeros derivados citados no texto
g = lambda f, t, k: R['r4'][f'{t}/{f}'][k]['mediana']
print('cpu c9s/maior outra', [round(g('c9s', t, 'cpu_s')/max(g(f, t, 'cpu_s') for f in ('clab', 'kne', 'netlab')), 2) for t in ('par', 'geant')], 'mem', [round(g('c9s', t, 'mem_mib')/max(g(f, t, 'mem_mib') for f in ('clab', 'kne', 'netlab')), 2) for t in ('par', 'geant')])
print('crescimento', {f: [round(g(f, 'geant', k)/g(f, 'par', k), 1) for k in ('cpu_s', 'mem_mib')] for f in F})
print('agrupar economiza', {t: round(1-1/v['razao']['mediana'], 3) for t, v in R['r3'].items()})
print('sep-agr x vazias', {t: (round(v['separada']['mediana']-v['agrupada']['mediana']), round(v['separada_vazia']['mediana']-v['agrupada_vazia']['mediana'])) for t, v in R['r3'].items()})
print('espera/pronta', {(f, m): round(R['r1'][f][m]['espera']['mediana']/R['r1'][f][m]['pronta']['mediana'], 3) for f in F for m in ('vm', 'metal')})
