#!/usr/bin/env python3
"""Refaz, dos dados reduzidos, os resultados, as tabelas e a figura de etapas do PDF v5 c0d69577, e compara com referencia/.

Uso: python3 -B reanalisar.py <pasta de saida nova>      (so biblioteca padrao; a figura pede matplotlib e a fonte Lato)

Os programas de programas/ sao os da analise, sem mudanca. Este arquivo so remonta, numa pasta temporaria, os registros que eles leem,
e entrega prontas as decisoes que na origem saem do texto bruto dos comandos: situacao, intervalos de tempo e sinais de cada criacao.
Portanto isto reproduz a conta, e nao a leitura do bruto, que fica fora do pacote.
"""
import csv, gzip, json, math, os, re, subprocess, sys, tempfile
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace as N
AQUI = Path(__file__).resolve().parent; PROG, REF = AQUI/'programas', AQUI/'referencia'; sys.path.insert(0, str(PROG)); sys.dont_write_bytecode = True
import analisar as C, regra_p34 as regra, resultados30 as X
NOMES = dict(kne='kne', clab='containerlab', netlab='netlab', c9s='clabernetes'); ESTADOS = dict(par=dict(healthy=(1, 1, 1), peer_as=(0, 0, 0), missing_b=(1, 0, 0), missing_a=(1, 1, 0)), tri=dict(healthy=(1, 1, 1), withdraw_b=(0, 1, 0), withdraw_a=(1, 0, 0), no_forward_c=(1, 1, 0)))

def le(nome):
    with gzip.open(AQUI/f'dados/{nome}.csv.gz', 'rt', newline='') as f: yield from csv.DictReader(f)
num = lambda v: math.inf if v == 'inf' else int(v)
faixa = lambda a, b: None if a == '' else (num(a), num(b))

def remonta(raiz):
    """Os registros reduzidos, no formato de pastas que os programas leem."""
    def poe(p, o): p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(o))
    ch = defaultdict(list); cs = defaultdict(dict); am = defaultdict(list)
    for x in le('comandos'): ch[x['dupla'], x['maquina'], x['rodada'], x['posicao']].append(dict(t0=int(x['inicio_ns']), t1=int(x['fim_ns'])))
    for x in le('criacoes'):
        c = ch[x['dupla'], x['maquina'], x['rodada'], x['posicao']]; M = dict(inicio=0) | {k: int(x[f'marco_{k}_ns']) for k in ('retorno', 'configurado', 'confirmado') if x[f'marco_{k}_ns'] != ''}
        poe(raiz/x['dupla']/x['maquina']/'serie'/f"{int(x['rodada']):02d}-{x['posicao']}-{x['ferramenta']}.json", dict(fluxo=x['ferramenta'], marcos=M, criar=c[0], chamadas=c[1:],
            tempos=dict(situacao=x['situacao'], retorno=faixa(x['retorno_min_ns'], x['retorno_max_ns']), pronto=faixa(x['pronta_min_ns'], x['pronta_max_ns']))))
    for x in le('defeitos'):
        v = None if x['sinal_1'] == '' else [int(x[f'sinal_{i}']) for i in (1, 2, 3)]
        poe(raiz/x['dupla']/'defeitos/serie'/f"{int(x['posicao']):02d}-{x['rede']}-{x['estado']}-{x['ferramenta']}.json", dict(topologia=x['rede'], estado=x['estado'], fluxo=x['ferramenta'], marcos={}, criar=None, chamadas=[], lido=[x['situacao'], v]))
    for x in le('consultas'): cs[x['dupla'], x['posicao']].setdefault(int(x['passagem']), dict(modo=x['modo'], vazia=x['vazia'] == '1', chamadas=[]))['chamadas'].append(dict(t0=int(x['inicio_ns']), t1=int(x['fim_ns']), no=int(x['no'])))
    for x in le('recursos'): am[x['dupla'], x['posicao']].append((x['instante_ns'], x['cpu_ocupada_centesimos'], 0, 0, 0, 0, x['mem_disponivel_kib'], 0, 0, 0))
    for x in le('consumo'):
        k = x['dupla'], x['posicao']; p = raiz/x['dupla']/'consumo/serie'/f"{int(x['posicao']):02d}-{x['rede']}-{x['ferramenta']}.json"
        M = dict(inicio=0) | {a: int(x[b]) for a, b in (('base0', 'marco_base_ns'), ('pronto', 'marco_pronta_ns')) if x[b] != ''}
        poe(p, dict(topologia=x['rede'], fluxo=x['ferramenta'], marcos=M, criar=None, chamadas=[], consultas=[cs[k][i] for i in sorted(cs[k])], situacao_lida=x['situacao']))
        with p.with_suffix('.csv').open('w', newline='') as f: w = csv.writer(f); w.writerow('t_ns user nice system irq softirq MemAvailable psi_cpu steal load1'.split()); w.writerows(am[k])

def condutor(pasta, o):
    """As mesmas chamadas que resultados30.py faz ao condutor da serie, respondidas pelos dados reduzidos."""
    R = N(tempos=lambda r: {k: tuple(v) if isinstance(v, list) else v for k, v in r['tempos'].items()})
    def duracoes(r):
        d = {}
        for p in r['consultas']: d.setdefault((p['modo'], p['vazia']), []).append((p['chamadas'][-1]['t1']-p['chamadas'][0]['t0'])/1e9)
        return d
    res = {(x['dupla'], x['maquina']): (int(x['resolucao_ns']), x['parada_na_serie_principal'] == '1') for x in le('resolucao')}
    def analisar(_):
        s = {}
        for b in o['duplas']:
            s[b] = {}
            for c in ('metal', 'vm'):
                g = {v: ([], []) for v in NOMES.values()}
                for p in sorted((pasta/b/c/'serie').glob('[0-9]*.json')): r = json.loads(p.read_text()); t = R.tempos(r); g[NOMES[r['fluxo']]][0].append(t['retorno']); g[NOMES[r['fluxo']]][1].append(t['pronto'])
                if res[b, c][1]: [v.append((0, math.inf)) for y in g.values() for v in y for _ in range(o['rodadas']-len(v))]
                s[b][c] = res[b, c][0], g
        return dict(cortes=o['cortes'], quedas_da_rede=o['quedas_da_rede']) | {k: dict(a_favor=v[0], contra=v[1], sem_sinal=v[2], p=float(v[3]), decide=v[4]) for k, v in regra.avaliar(s, o['duplas']).items()}
    return N(analisar=analisar, ler=lambda _: o, admitidas=lambda _: o['duplas'], R=R, D=N(julgar=lambda r: (*r['lido'], None), ESTADOS=ESTADOS), U=N(julgar=lambda r: (r['situacao_lida'], None), duracoes=duracoes), lado=lambda *_: pasta/'extras.json')

def solto(s):
    """Saida em texto sem a ordem dos campos, que depende da ordem dos arquivos no disco, nem a linha "cod 0", que o executor pos no fim das referencias."""
    return [sorted(re.findall(r"'[^']+': (?:\([^)]*\)|[^,{}()]+)", l))+[re.sub(r'\{.*?\}', '', l)] for l in s.splitlines() if l != 'cod 0']

def main():
    if len(sys.argv) != 2: raise SystemExit(__doc__)
    S = Path(sys.argv[1]).resolve(); S.mkdir(parents=True); ruim = []
    def compara(nome, a, b, f=lambda s: s): ok = f(a) == f(b); print('igual    ' if ok else 'DIFERENTE', nome); ruim.extend([nome]*(not ok))
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)/'serie'; remonta(t); o = json.loads((AQUI/'dados/serie.json').read_text()); (t/'extras.json').write_text(json.dumps(o['extras']))
        X.escreve(X.medir(t, condutor(t, o), C), S/'resultados')
        for p in sorted((REF/'resultados').iterdir()): compara(f'resultados/{p.name}', (S/'resultados'/p.name).read_text(), p.read_text())
        (S/'atraso').mkdir(); roda = lambda prog, *a: subprocess.run([sys.executable, '-B', str(PROG/prog), *map(str, a)], capture_output=True, text=True, check=True, env=os.environ | dict(O=str(t.parent), D=str(t))).stdout; (t.parent/'p34-artigo').symlink_to(PROG)
        for prog, sai, a in (('degrau.py', 'degrau.txt', ()), ('degrau_consultas.py', 'degrau_consultas.txt', (S/'resultados/resultados.json',)), ('ordem_clabernetes.py', 's1.txt', ()), ('degrau_ordem.py', 'degrau_ordem.txt', ()), ('confere_v2.py', 'confere_v2.txt', ())):
            x = roda(prog, t, *a); (S/'atraso'/sai).write_text(x)
            if (REF/'atraso'/sai).exists(): compara(f'atraso/{sai}', x, (REF/'atraso'/sai).read_text(), solto)
            else: print('sem referencia', f'atraso/{sai}')
    (S/'tab').mkdir(); (S/'fig').mkdir(); g = subprocess.run([sys.executable, '-B', str(PROG/'gera.py'), str(S/'resultados/resultados.json'), str(S), str(AQUI/'programas/figuras')], capture_output=True, text=True); (S/'gera.txt').write_text(g.stdout+g.stderr)
    for p in sorted((REF/'tab').iterdir()): compara(f'tab/{p.name}', (S/'tab'/p.name).read_text() if (S/'tab'/p.name).exists() else '', p.read_text())
    print('figura de etapas', 'gerada' if g.returncode == 0 else 'NAO gerada: '+(g.stderr.strip().splitlines() or ['?'])[-1]); print('RESULTADO', 'tudo igual' if not ruim else f'{len(ruim)} diferentes: {ruim}'); sys.exit(bool(ruim))
if __name__ == '__main__': main()
