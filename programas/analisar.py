#!/usr/bin/env python3
"""Consumo por recriacao e por intervalo entre marcos, descontada a base de 10 s.
Uso: analisar.py <pasta com a/ e b/> <fase> <saida.json>

Os intervalos seguem os marcos do executor. O trabalho que cai em cada um depende do fluxo: no
Clabernetes o comando retorna logo e a criacao dos nos ocorre em retorno_configurado. Pelo mesmo motivo,
limpeza0_limpeza1 nele cobre so o pedido de remocao, nao a remocao dos nos.
- estado de cada janela: 'completa' quando ha amostra antes e depois dos dois marcos, sem lacuna maior que LIM s
  sobre eles, e a base tambem serve; 'parcial' quando so parte foi amostrada, por menor que seja a falta;
  'ausente' sem amostra util. LIM e tolerancia do espaco entre amostras, nunca da duracao medida.
- base: e uma taxa, dividida pela duracao de fato amostrada (base_janela_s). Precisa de amostra depois do marco de
  inicio, sem lacuna, e pode comecar ate LIM s depois do marco base0, porque medir.py liga o amostrador nesse marco.
- limpeza0_limpeza1 em medir.py: o amostrador para no proprio marco, e por isso a CPU sai sempre como parcial.
- cpu_s: diferenca dos contadores acumulados, menos a taxa da base, so em janela completa. Uma lacuna no
  meio nao perde CPU. cpu_lim_s traz os limites dados pelas amostras vizinhas aos marcos. Em janela parcial
  o valor vai para cpu_parcial_s, com a duracao coberta em cpu_janela_s, e nunca se junta ao das completas.
- mem_pico_mib: maior aumento sobre a base entre as amostras DENTRO do intervalo. E nivel, nao acrescimo
  do intervalo. Com lacuna acima de LIM, no meio ou na borda, o pico real pode ter escapado: o valor vai
  para mem_pico_minimo_mib, limite inferior, e nao entra em mediana. Nao exige amostra alem do marco, porque
  nivel nao se acumula; a CPU exige.
- regime_nucleos e mem_regime_mib: taxa e nivel dos ultimos 10 s, divididos pela duracao amostrada (regime_janela_s).
- cobertura: parte da duracao entre amostras distantes no maximo LIM s. lacunas: as maiores que LIM.
- linha: mem_pico_pronto_mib vai do inicio a prontidao; mem_pico_mib vai ate o fim do regime.
Recriacao sem CSV conserva os tempos e tem consumo nulo. Cada metrica tem o seu denominador.

Situacao da recriacao, pelos codigos de saida e pela duracao da fase em que parou:
- aprovada; censura_teto (a fase chegou ao teto); censura_interna (o roteiro no no esgotou a propria
  espera, saidas 11 a 13 na configuracao e 21 na verificacao); falha (erro da ferramenta, tentativas de ping esgotadas
  ou saida sem aprovacao); registro_invalido (o arquivo nao pode ser lido; a linha fica, sem tempos).
pronto_s so existe em recriacao aprovada. O fim de uma verificacao reprovada fica em fim_verificacao_s. censura_s e o
ultimo instante em que a falta de prontidao foi observada, e falha_s o da primeira chamada com problema. registro_s e
quando o executor anotou o desfecho e nao serve de tempo de rede.

Evidencia: a serie do executor medir.py comprova 'conectividade' (sessoes, rota pela interface de dados e
ao menos uma resposta por destino). So medir_estrito.py grava respostas e proximo salto por destino. Nessa serie
a situacao e refeita do bruto por contrato_estrito.julgar: aprovacao que o bruto ou os marcos finais nao sustentam perde pronto_s e e
listada em contrato.divergencias. rotas_s e o inicio da janela em que as leituras de todos os nos valem juntas.
"""
import csv, json, random, statistics as st, sys
import contrato_estrito as K
from bisect import bisect_left, bisect_right
from pathlib import Path
HZ = 100; LIM = 0.5  # segundos, o dobro do periodo nominal de amostragem
FL = ['clab', 'netlab', 'kathara', 'kne', 'c9s']; TP = ['par', 'abilene', 'geant']
BUSY = ('user', 'nice', 'system', 'irq', 'softirq')
INTERVALOS = [('base0', 'inicio'), ('inicio', 'retorno'), ('retorno', 'configurado'), ('configurado', 'pronto'), ('pronto', 'regime1'), ('limpeza0', 'limpeza1')]
M = ['retorno_s', 'configurado_s', 'rotas_s', 'pronto_s', 'cpu_s', 'regime_nucleos', 'mem_pico_pronto_mib', 'mem_pico_mib', 'mem_regime_mib', 'pressao_cpu_s', 'roubo_s']
MI = ['duracao_s', 'cpu_s', 'cpu_parcial_s', 'cpu_janela_s', 'mem_pico_mib', 'cobertura', 'amostras', 'maior_lacuna_s']

def ler(c):
    """Devolve as amostras integras e quantas linhas foram descartadas (ultima linha cortada, por exemplo)."""
    if not c.exists(): return None, 0, 'csv ausente'
    a, ruins = [], 0
    with open(c) as f:
        for x in csv.DictReader(f):
            try: a.append(dict(t=int(x['t_ns']), cpu=sum(int(x[k]) for k in BUSY)/HZ, mem=int(x['MemAvailable'])/1024, psi=int(x['psi_cpu'])/1e6, roubo=int(x['steal'])/HZ, fim=float(x['load1'])))
            except (TypeError, ValueError, KeyError): ruins += 1
    return (a, ruins, None) if len(a) >= 2 else (None, ruins, 'csv com menos de duas amostras')

def em(t, s, q):
    """Contador acumulado no instante q, interpolado; q fora da janela amostrada usa a borda."""
    i = min(max(bisect_left(t, q), 1), len(t)-1); f = min(1, max(0, (q-t[i-1])/(t[i]-t[i-1])))
    return s[i-1]+f*(s[i]-s[i-1])

def intervalo(t, cpu, mem, q0, q1, taxa, base, base_ok=True):
    dur = (q1-q0)/1e9; o = dict(duracao_s=dur, estado='ausente', amostras=0, cobertura=0.0, lacunas=None, maior_lacuna_s=None, cpu_s=None, cpu_lim_s=None,
        cpu_parcial_s=None, cpu_janela_s=0.0, mem_pico_mib=None, mem_pico_minimo_mib=None)
    if t is None: return o
    a, b = bisect_left(t, q0), bisect_right(t, q1)  # amostras dentro: a..b-1
    pares = [(t[i], t[i+1]) for i in range(max(a-1, 0), min(b, len(t)-1)) if t[i+1] > q0 and t[i] < q1]
    cob = sum(min(y, q1)-max(x, q0) for x, y in pares if (y-x)/1e9 <= LIM)/1e9
    lac = [(max(x, q0), min(y, q1)) for x, y in pares if (y-x)/1e9 > LIM]
    # borda sem amostra (partida ou parada do amostrador) reduz a cobertura e so vira lacuna acima de LIM
    bordas = [(x, y) for x, y in ((q0, min(t[0], q1)), (max(t[-1], q0), q1)) if y > x]
    lac += [(x, y) for x, y in bordas if (y-x)/1e9 > LIM]
    # um marco dentro de uma lacuna deixa incerta a divisao da CPU entre os dois intervalos vizinhos
    solta = any((y-x)/1e9 > LIM for x, y in bordas) or any((y-x)/1e9 > LIM and (x < q0 < y or x < q1 < y) for x, y in pares)
    envolve = t[0] <= q0 and t[-1] >= q1; i0, i1 = max(q0, t[0]), min(q1, t[-1])
    o |= dict(amostras=b-a, cobertura=cob/dur if dur else None, lacunas=[dict(de_s=(x-q0)/1e9, dur_s=(y-x)/1e9) for x, y in sorted(lac)],
        maior_lacuna_s=max([y-x for x, y in pares]+[y-x for x, y in bordas], default=0)/1e9)
    if i1 <= i0 or taxa is None: return o
    v = em(t, cpu, i1)-em(t, cpu, i0)-taxa*(i1-i0)/1e9; o |= dict(cpu_janela_s=(i1-i0)/1e9)
    o['estado'] = 'completa' if envolve and base_ok and not solta else 'parcial'; o['cpu_s' if o['estado'] == 'completa' else 'cpu_parcial_s'] = v
    if o['estado'] == 'completa':
        ini0, fim1 = bisect_right(t, q0)-1, bisect_left(t, q1)
        o['cpu_lim_s'] = [(cpu[b-1]-cpu[a] if b > a else 0)-taxa*dur, cpu[fim1]-cpu[ini0]-taxa*dur]
    if b > a: o['mem_pico_mib' if base_ok and not lac else 'mem_pico_minimo_mib'] = base-min(mem[a:b])
    return o

FASES = [('criar', 'inicio', 'retorno'), ('conf', 'retorno', 'configurado'), ('verif', 'configurado', 'pronto')]
ESPERA = dict(criar=set(), conf={11, 12, 13}, verif={21})  # espera interna esgotada, na fase que a gera. 22 conta tentativas de ping, que podem falhar na hora, sem esperar

def situacao(r):
    if r['ok']: return 'aprovada'
    m = r['marcos']; de = dict((f, i) for f, i, _ in FASES)[r['falha']]; fim = dict((f, y) for f, _, y in FASES)[r['falha']]
    x = r.get(r['falha']) or []; rcs = {y['rc'] for y in (x if isinstance(x, list) else [x])}-{0}
    if (m.get(fim, m['falha'])-m[de])/1e9 >= r['teto_s']: return 'censura_teto'
    return 'censura_interna' if rcs and rcs <= ESPERA[r['falha']] else 'falha'

def auditar(r):
    """O que o bruto permite dizer do contrato e do prazo de cada fase, sem supor o que nao foi gravado."""
    m = r['marcos']; F = [(f, x, 'verificado' if f == 'verif' and 'verificado' in m else y) for f, x, y in FASES]
    dur = {f: (m[y]-m[x])/1e9 for f, x, y in F if x in m and y in m}
    o = dict(fases_s=dur, fase_acima_do_teto=[f for f, d in dur.items() if d > r['teto_s']])
    v = [x for x in r.get('verif') or [] if x['rc'] == 0 and 'ciclos=' in x['out']]
    if r.get('serie') == 'estrita':
        sit, fase, prob = K.julgar(r); ap = r['ok'] and sit == 'aprovada'; rod = r['verif_anteriores']+[r['verif']] if r.get('verif') else []
        obs = K.observado(r, sit, fase, prob)
        # so aprova o que o executor aprovou e o bruto sustenta; divergencia fica a vista
        if fora := K.encadeamento(r): ap = False; prob = prob | dict(marcos=fora)
        if fora and sit == 'aprovada': dv = f"executor {r['situacao']}, marcos finais invalidos"; sit = 'falha'
        elif r['ok'] == (sit == 'aprovada'): dv = None if r['situacao'] == sit else f"executor {r['situacao']}, bruto {sit}"
        else: dv = f"executor {r['situacao']}, bruto {sit}"; sit = 'falha' if sit in ('aprovada', 'pendente') else sit
        o |= dict(evidencia='estrita' if ap else 'reprovada', situacao=sit, fase=fase or r.get('falha'), problemas=prob, divergencia=dv, observado_ns=obs, sondas=K.contar(rod, r['esperado'], r['fluxo'] == 'kathara'))
        return o | (K.conjunta(r) if ap else {})
    # Na imagem usada, ping completo leva 0,40 s e com qualquer resposta perdida leva 1,40 s ou mais. Um no
    # que terminou em menos de 0,4 s por destino, 0,1 s por ciclo e 1 s nao pode ter perdido resposta aceita.
    folga = [(x['t1']-x['t0'])/1e9-0.4*(r['nos']-1)-0.1*int(x['out'].split('ciclos=')[1].split()[0]) for x in v]
    return o | dict(evidencia='conectividade' if r['ok'] else 'reprovada', nos_verificados=len(v), nos_sem_perda_certificada=sum(f < 1 for f in folga), folga_max_s=max(folga, default=None))

def medir(p):
    r = json.loads(p.read_text()); m = r['marcos']; ini = m['inicio']; seg = lambda k: (m[k]-ini)/1e9 if k in m else None
    c = auditar(r); estrita = r.get('serie') == 'estrita'; ap = c['evidencia'] == 'estrita' if estrita else bool(r['ok']); o = dict(inst=p.parts[-4], bloco=r['bloco'], topo=r['topologia'], fluxo=r['fluxo'], ok=ap, situacao=c['situacao'] if estrita else situacao(r), retorno_s=seg('retorno'), configurado_s=seg('configurado'),
        pronto_s=seg('pronto') if ap else None, fim_verificacao_s=seg('verificado' if 'verificado' in m else 'pronto'), contrato=c)
    if 'rotas_ns' in c: o['rotas_s'] = (c['rotas_ns']-ini)/1e9
    if not ap:
        o |= dict(falha=c['fase'] if estrita else r['falha'], registro_s=seg('falha'), censura_s=None, falha_s=None); x = r.get(o['falha']) or []
        # medir.py: a ultima chamada sem sucesso na censura, a primeira na falha
        w = [y['t1'] for y in (x if isinstance(x, list) else [x]) if y['rc']]; q = c['observado_ns'] if estrita else (max if o['situacao'].startswith('censura') else min)(w, default=None)
        o['censura_s' if o['situacao'].startswith('censura') else 'falha_s'] = (q-ini)/1e9 if q is not None else None
    a, ruins, erro = ler(p.with_suffix('.csv')); o |= dict(csv=erro or 'ok', linhas_descartadas=ruins)
    t = cpu = mem = taxa = base = None; base_ok = False
    if a:
        t, cpu, mem, psi, roubo = ([x[k] for x in a] for k in ('t', 'cpu', 'mem', 'psi', 'roubo'))
        b0, b1 = max(m['base0'], t[0]), min(ini, t[-1]); antes = [v for q, v in zip(t, mem) if b0 <= q < ini]
        if b1 > b0 and antes:
            taxa = (em(t, cpu, b1)-em(t, cpu, b0))/((b1-b0)/1e9); base = st.median(antes)
            base_ok = t[-1] >= ini and not intervalo(t, cpu, mem, m['base0'], ini, 0, 0)['lacunas']
        o |= dict(base_nucleos=taxa, base_janela_s=(b1-b0)/1e9, base_completa=base_ok, maior_lacuna_s=max(y-x for x, y in zip(t, t[1:]))/1e9)
    J = lambda x, y: intervalo(t, cpu, mem, x, y, taxa, base, base_ok)
    o['intervalos'] = {f'{x}_{y}': J(m[x], m[y]) for x, y in INTERVALOS if x in m and y in m and m[x] < m[y]}
    if 'verificado' in m and 'pronto' not in m: o['intervalos']['configurado_verificado'] = J(m['configurado'], m['verificado'])
    if not ap: return o
    fim, reg = m['pronto'], m['regime1']; dez = reg-10_000_000_000; P, T, Z = J(ini, fim), J(ini, reg), J(dez, reg)
    if a and (P['estado'] != 'completa' or any(x['lacunas'] or x['mem_pico_mib'] is None for x in (P, T))): o['csv'] = 'csv com lacuna ate o fim do regime'
    o |= dict(cpu_s=P['cpu_s'], cpu_parcial_s=P['cpu_parcial_s'], cpu_janela_s=P['cpu_janela_s'], mem_pico_pronto_mib=P['mem_pico_mib'], mem_pico_pronto_minimo_mib=P['mem_pico_minimo_mib'],
        mem_pico_mib=T['mem_pico_mib'], mem_pico_minimo_mib=T['mem_pico_minimo_mib'], regime_nucleos=None, mem_regime_mib=None, pressao_cpu_s=None, roubo_s=None)
    if P['estado'] == 'completa':
        o |= dict(cpu_bruta_s=em(t, cpu, fim)-em(t, cpu, ini), pressao_cpu_s=em(t, psi, fim)-em(t, psi, ini), roubo_s=em(t, roubo, fim)-em(t, roubo, ini))
    # taxa e nivel, nao total: valem sobre a duracao amostrada, desde que nenhuma lacuna, nem na borda, passe de LIM
    if base_ok and Z['amostras'] and not Z['lacunas']:
        o |= dict(regime_janela_s=Z['cpu_janela_s'], regime_nucleos=(Z['cpu_s'] if Z['estado'] == 'completa' else Z['cpu_parcial_s'])/Z['cpu_janela_s'], mem_regime_mib=base-st.median(v for q, v in zip(t, mem) if dez <= q <= reg))
    return o

def linha(p):
    """Um registro ilegivel nao interrompe o lote nem some da conta."""
    try: return medir(p)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
        b, topo, _, fluxo = p.stem.split('-'); return dict(inst=p.parts[-4], bloco=int(b), topo=topo, fluxo=fluxo, ok=False, situacao='registro_invalido', pronto_s=None, falha=None, censura_s=None, falha_s=None, csv='nao analisado',
            intervalos={}, contrato=dict(evidencia='reprovada', fase_acima_do_teto=[], problemas={}, divergencia=f'registro ilegivel: {type(e).__name__} {e}'))

def resumir(L):
    rng = random.Random(34); res = {}
    for tp in TP:
        ref = {(x['inst'], x['bloco']): x for x in L if x['topo'] == tp and x['fluxo'] == 'clab' and x['ok']}
        for f in FL:
            g = [x for x in L if x['topo'] == tp and x['fluxo'] == f]; k = [x for x in g if x['ok']]
            if not g: continue
            sit = [x['situacao'] for x in g]
            e = dict(n=len(g), concluidas=len(k), situacoes={x: sit.count(x) for x in sorted(set(sit))}, com_consumo=sum(x.get('cpu_s') is not None for x in k), evidencia={x: n for x in ('estrita', 'conectividade') if (n := sum(y['contrato']['evidencia'] == x for y in k))})
            # censura: a prontidao, se viesse, seria depois de censura_s. A mediana fica entre as duas hipoteses extremas.
            c = [x['censura_s'] for x in g if x['situacao'].startswith('censura') and x['censura_s'] is not None]; v = [x['pronto_s'] for x in k]
            if c and v: e['mediana_pronto_com_censura'] = dict(n=len(v+c), de=st.median(v+c), ate=y if (y := st.median(v+[float('inf')]*len(c))) != float('inf') else None)
            for q in M:
                kk = [x for x in k if x.get(q) is not None]; v = [x[q] for x in kk]
                if not v: continue
                e[q] = dict(n=len(v), mediana=st.median(v), minimo=min(v), maximo=max(v), por_instancia={i: st.median(w) for i in 'ab' if (w := [x[q] for x in kk if x['inst'] == i])})
                d = {i: [x[q]-y[q] for x in kk if x['inst'] == i and (y := ref.get((i, x['bloco']))) and y.get(q) is not None] for i in 'ab'}; d = {i: w for i, w in d.items() if w}
                if f != 'clab' and d:
                    bs = sorted(st.median(sum((rng.choices(w, k=len(w)) for w in d.values()), [])) for _ in range(5000))
                    e[q]['dif_clab'] = dict(mediana=st.median(sum(d.values(), [])), ic95=[bs[125], bs[4874]], pares=sum(map(len, d.values())))
            # so concluidas; as falhas ficam em 'falhas', com os intervalos alcancados
            e['intervalos'] = {}
            for x, y in INTERVALOS:
                n = f'{x}_{y}'; w = [z['intervalos'][n] for z in k if n in z['intervalos']]
                if not w: continue
                e['intervalos'][n] = dict(n=len(w), com_lacuna=sum(bool(z['lacunas']) for z in w), estados={h: q for h in ('completa', 'parcial', 'ausente') if (q := sum(z['estado'] == h for z in w))}, sem_amostra=sum(z['amostras'] == 0 for z in w)) | {
                    q: dict(n=len(v), mediana=st.median(v), minimo=min(v), maximo=max(v)) for q in MI if (v := [z[q] for z in w if z[q] is not None])}
            res[f'{tp}/{f}'] = e
    return res

def main():
    R, fase, saida = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]); P = [R/i/'dados'/fase for i in ('a', 'b')]
    L = [linha(p) for d in P for p in sorted(d.glob('[0-9]*.json'))]
    # CSV sem JSON: recriacao em andamento na hora da copia ou interrompida antes de gravar
    orfaos = [str(c.relative_to(R)) for d in P for c in sorted(d.glob('[0-9]*.csv')) if not c.with_suffix('.json').exists()]
    falhas = [x for x in L if not x['ok']]; semcsv = [x for x in L if x['csv'] != 'ok']; res = resumir(L)
    C = [x['contrato'] for x in L if x['ok']]
    contrato = dict(evidencia={e: n for e in ('estrita', 'conectividade') if (n := sum(c['evidencia'] == e for c in C))}, fases_acima_do_teto=sum(bool(x['contrato']['fase_acima_do_teto']) for x in L),
        recriacoes_sem_perda_certificada=sum(c.get('nos_verificados', 0) > 0 and c['nos_verificados'] == c['nos_sem_perda_certificada'] for c in C),
        nos=sum(c.get('nos_verificados', 0) for c in C), nos_sem_perda_certificada=sum(c.get('nos_sem_perda_certificada', 0) for c in C))
    if dv := [{k: x[k] for k in ('inst', 'bloco', 'topo', 'fluxo')} | dict(divergencia=x['contrato']['divergencia'], problemas=x['contrato']['problemas']) for x in L if x['contrato'].get('divergencia')]: contrato['divergencias'] = dv
    if s := [x['contrato']['sondas'] for x in L if 'sondas' in x['contrato']]: contrato['sondas'] = {k: sum(x[k] for x in s) for k in s[0]}
    saida.write_text(json.dumps(dict(fase=fase, recriacoes=len(L), situacoes={s: sum(x['situacao'] == s for x in L) for s in sorted({x['situacao'] for x in L})}, contrato=contrato, limite_lacuna_s=LIM, falhas=falhas,
        consumo_incompleto=[{k: x[k] for k in ('inst', 'bloco', 'topo', 'fluxo', 'ok', 'csv')} for x in semcsv], csv_sem_json=orfaos,
        maior_lacuna_amostra_s=max((x['maior_lacuna_s'] for x in L if 'maior_lacuna_s' in x), default=None), resumo=res, linhas=L), indent=1))
    print(len(L), 'recriacoes', len(falhas), 'falhas', len(semcsv), 'com consumo incompleto', len(orfaos), 'CSV sem JSON'); print('contrato', contrato)
    for k, e in res.items():
        g = lambda c, f: format(e[c]['mediana'], f)+f" (n={e[c]['n']})" if c in e else '-'
        print(f"{k:16} {e['situacoes']} fim da verificacao {g('pronto_s', '.2f')} s  cpu {g('cpu_s', '.2f')} s  pico ate o fim da verificacao {g('mem_pico_pronto_mib', '.0f')} MiB, ate o fim do regime {g('mem_pico_mib', '.0f')} MiB  regime {g('mem_regime_mib', '.0f')} MiB {g('regime_nucleos', '.3f')} nucleo")
        for n, v in e['intervalos'].items():
            q = lambda c, f: format(v[c]['mediana'], f) if c in v else '-'
            print(f"    {n:21} {q('duracao_s', '.2f'):>7} s  cpu {q('cpu_s', '.2f'):>7} s  pico {q('mem_pico_mib', '.0f'):>6} MiB  cobertura min {format(v['cobertura']['minimo'], '.3f') if 'cobertura' in v else '-'}  sem amostra {v['sem_amostra']}/{v['n']}  com lacuna {v['com_lacuna']}/{v['n']}")

if __name__ == '__main__':
    main()
