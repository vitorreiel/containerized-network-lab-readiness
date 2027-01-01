#!/usr/bin/env python3
"""Contrato estrito por destino: tres respostas para tres sondas e proximo salto previsto.
Uso: contrato_estrito.py <pasta entradas>  (acrescenta estrito-n*.sh, confe-n*.sh e esperado.json ao que gerar.py criou)

Proximo salto previsto: qualquer vizinho em um caminho de menor numero de sistemas autonomos ate o destino.
Em malha ha empates, e o BGP pode escolher qualquer um deles; exigir um unico vizinho reprovaria rede correta.
As rotas e sessoes sao lidas antes e depois das sondas. Se mudaram, mesmo entre duas alternativas aceitas, o no
recomeca, e as leituras e sondas da volta descartada continuam na saida.

Cada sonda sai em duas linhas, ENVIO antes e SONDA depois, para que uma interrupcao nunca apague tentativa concluida.
A saida inteira e reconferida linha a linha por ler(): formato, ordem, numeracao e tempos. Uma linha fora do lugar
invalida o registro do no.

Erro de quem mede nao e rede atrasada. A resposta de vtysh, ip e ping so vale inteira, na forma medida na imagem da campanha.
Uma mensagem a mais, mesmo junto de um resultado bom, ja a desqualifica. Qualquer outra vira erro daquele instrumento,
gravado com codigo, texto e instante assim que ele termina, antes de chamar o seguinte. A saida do ping fica gravada
inteira, sem corte, com '|' no fim de cada linha e '?' no lugar de byte nao imprimivel; de vtysh e ip ficam os ultimos 160 bytes. Se o erro se resolve, fica contado. Se ainda dura quando o tempo acaba, o desfecho e falha, nao censura.
"""
import json, re, sys
from collections import deque
from pathlib import Path
PRAZO = 24  # saida do roteiro quando o prazo comum da fase termina antes da aprovacao

def esperado(n, enlaces):
    """Para cada no, os enderecos dos vizinhos BGP previstos e, por destino, os pares proximo-salto@interface aceitos."""
    viz = [[] for _ in range(n)]
    for l in enlaces:
        viz[l['a']].append((l['b'], f"{l['bip']}@{l['ai']}")); viz[l['b']].append((l['a'], f"{l['aip']}@{l['bi']}"))
    dist = []
    for i in range(n):
        d = {i: 0}; q = deque([i])
        while q:
            x = q.popleft()
            for y, _ in viz[x]:
                if y not in d: d[y] = d[x]+1; q.append(y)
        dist.append(d)
    return [dict(sessoes=sorted((s.split('@')[0] for _, s in viz[i]), key=lambda v: [int(o) for o in v.split('.')]), saltos={str(j): sorted(s for y, s in viz[i] if dist[y][j] == dist[i][j]-1) for j in range(n) if j != i}) for i in range(n)]

# Conferencia da resposta inteira, em awk, que a imagem traz. Cada programa so responde se nada falta nem sobra.
# VIZINHOS: le o JSON do vtysh, um campo por linha como a imagem o escreve, com virgulas, aninhamento e chaves sem repeticao.
# Devolve cada vizinho de peers com o seu estado, em ordem de endereco, ou 'nenhuma', se totalPeers confere. Senao, '-'.
IP4 = r'''function ip4(s, o, k, n) { n=split(s, o, "."); if (n!=4) return 0
  for (k=1; k<=4; k++) if (o[k] !~ /^(0|[1-9][0-9]?[0-9]?)$/ || o[k]+0>255) return 0; return 1 }
'''
VIZINHOS = IP4+r'''function ordem(s, o) { split(s, o, "."); return ((o[1]*256+o[2])*256+o[3])*256+o[4] }
{ l=$0 }
NR==1 { if (l=="{}") u=1; else if (l=="{") { d=1; a=1 } else b=1; next }
b || u || !d { b=1; next }
{ sub(/^ +/, "", l); v=sub(/,$/, "", l) }
l=="}" { if (c || d==3 && p[2]=="peers" && !z) b=1; c=v; a=0; d--; if (!d && v) b=1; next }
{ if (!a && !c || !match(l, /^"[^"\\]*":/)) { b=1; next }
  k=substr(l, 2, RLENGTH-3); x=substr(l, RLENGTH+1); s=""; for (i=2; i<=d; i++) s=s "/" p[i]; if (w[s "/" k]++) b=1; c=v; a=0
  if (d==1 && k=="peers") { P=1; if (x !~ /^[{]/) b=1 } }
x=="{" { if (v) b=1; p[++d]=k; a=1; c=0; if (d==3 && p[2]=="peers") { V[++n]=k; z=0; if (!ip4(k)) b=1 } next }
x !~ /^("[^"\\]*"|-?(0|[1-9][0-9]*)([.][0-9]+)?|true|false|null|[{][}])$/ || d==2 && p[2]=="peers" { b=1 }
d==3 && p[2]=="peers" && k=="state" { z=1; if (x !~ /^"[A-Za-z]+( [(][A-Za-z]+[)])?"$/) b=1; gsub(/"/, "", x); gsub(/ /, "_", x); S[k=p[3]]=x }
d==1 && k=="totalPeers" { t=x }
END { if (u ? b : b || d || !P || (n+0) "" != t "") { print "-"; exit }
  for (i=2; i<=n; i++) for (j=i; j>1 && ordem(V[j-1])>ordem(V[j]); j--) { k=V[j]; V[j]=V[j-1]; V[j-1]=k }
  r=""; for (i=1; i<=n; i++) r=r (i>1 ? "," : "") V[i] ":" S[V[i]]; print n ? r : "nenhuma" }'''
# ROTA: le a resposta de ip route get para o destino x. Devolve proximo salto ('-' se direto) e interface, ou nada.
ROTA = IP4+r'''NR==1 { v="-"; i=2; if ($2=="via") { v=$3; i=4; if (!ip4(v)) b=1 } d=$(i+1)
  if ($1!=x || $i!="dev" || d !~ /^[A-Za-z0-9_.-]+$/ || $(i+2)!="src" || !ip4($(i+3)) || $(i+4)!="uid" || $(i+5) !~ /^[0-9]+$/ || NF!=i+5) b=1; next }
!/^ +cache *$/ { b=1 }
END { if (NR==2 && !b) print v, d }'''
# PING: le a saida e os erros do ping de s para x, da primeira a ultima linha. Devolve 3/recebidas, 'sem_rota' ou '-'. O resumo
# tem de bater com as respostas listadas, e o aviso de falta de rota so vale sozinho no fim. Mais de 20 duplicadas contam como erro.
PING = r'''NR==1 { f=1; if ($0 != "PING " x " (" x ") from " s ": 56 data bytes") b=1; next }
f==1 && index($0, "64 bytes from " x ": seq=")==1 { q=substr($0, length("64 bytes from " x ": seq=")+1); k=substr(q, 1, 1); g=(q ~ /DUP/)
  if (q !~ /^[0-2] ttl=[0-9]+ time=[0-9]+[.][0-9][0-9][0-9] ms( [(]DUP![)])?$/ || g != (k in V)) b=1; V[k]=1; if (g) m++; else n++; next }
f==1 && n<3 && /^ping: sendto: (Network unreachable|Host is unreachable)$/ { f=6; next }
f==1 && $0=="" { f=2; next }
f==2 && $0==("--- " x " ping statistics ---") { f=3; next }
f==3 && $0==("3 packets transmitted, " (n+0) " packets received, " (m ? m " duplicates, " : "") int((3-n)*100/3) "% packet loss") { f=n ? 4 : 5; next }
f==4 && /^round-trip min\/avg\/max = [0-9]+[.][0-9][0-9][0-9]\/[0-9]+[.][0-9][0-9][0-9]\/[0-9]+[.][0-9][0-9][0-9] ms$/ { f=5; next }
{ b=1 }
END { if (b || m>20 || f<5) print "-"; else if (f==6) print "sem_rota"; else print "3/" (n+0) }'''

def sonda(texto, s, x):
    """A mesma leitura de PING, refeita do texto gravado, em que '|' marca o fim de cada linha."""
    L = texto.split('|'); L = L[:-1] if L[-1] == '' else L; V = []; dup = 0; k = 1; ms = r'[0-9]+\.[0-9]{3}'
    if not L or L[0] != f'PING {x} ({x}) from {s}: 56 data bytes': return '-'
    while k < len(L) and (m := re.fullmatch(rf'64 bytes from {re.escape(x)}: seq=([0-2]) ttl=[0-9]+ time={ms} ms( \(DUP!\))?', L[k])):
        if bool(m[2]) != (m[1] in V): return '-'
        if m[2]: dup += 1
        else: V.append(m[1])
        k += 1
    n = len(V); F = L[k:]
    if dup > 20: return '-'
    if n < 3 and F in (['ping: sendto: Network unreachable'], ['ping: sendto: Host is unreachable']): return 'sem_rota'
    if F[:3] != ['', f'--- {x} ping statistics ---', f'3 packets transmitted, {n} packets received, '+f'{dup} duplicates, '*bool(dup)+f'{(3-n)*100//3}% packet loss']: return '-'
    return f'3/{n}' if (len(F) == 4 and re.fullmatch(f'round-trip min/avg/max = {ms}/{ms}/{ms} ms', F[3]) if n else len(F) == 3) else '-'

def roteiro(i, e):
    """Roteiro do no i. Cada volta grava a leitura 1, o envio e o resultado de cada sonda e a leitura 2, na hora em que
    ocorrem. So termina com as duas leituras iguais."""
    V = ','.join(f'{v}:Established' for v in e['sessoes']) or 'nenhuma'; D = ' '.join(e['saltos']); casos = '|'.join(f'"{j} {s}"' for j, S in e['saltos'].items() for s in S)
    return f"""fim=$(( $(cut -d. -f1 /proc/uptime) + ${{PRAZO:-300}} ))
rel() {{ read u _ </proc/uptime; }}
relogio() {{ read b </proc/sys/kernel/random/boot_id; o=; while read x y z; do o="$o$x:$y:$z,"; done 2>/dev/null </proc/self/timens_offsets
 echo "RELOGIO $1 boot=$b desvio=${{o:--}}"; }}
diz() {{ tr -cs '!-~' ' ' </tmp/p | tail -c 160; }}
tudo() {{ tr -c ' -{{}}~\\n' '?' </tmp/p | tr '\\n' '|'; }}
marca() {{ eval "f=\\$F$2"; [ "$3" = "$f" ] || {{ echo "INSTRUMENTO $w em=$u $1 ${{3:-ok}}"; eval "F$2=\\$3"; }}; }}
prazo() {{ rel; [ ${{u%.*}} -lt $fim ] || {{ echo "CONTRATO_PRAZO volta=$w ciclos=$k em=$u sessoes=$e rotas=$r destino=$j fora:$m"; exit {PRAZO}; }}; }}
olha() {{ rel; la=$u; t=; vtysh -c 'show bgp ipv4 unicast summary json' >/tmp/p 2>&1; c=$?; rel; e=$(awk '{VIZINHOS}' /tmp/p)
 case "$c $e" in "0 nenhuma"|"0 "[0-9]*) ;; *) e=-; t="saida=$c diz=$(diz)";; esac
 marca vtysh v "$t"
 r=0; m=; R=
 for x in {D}; do v=!; d=-; t=; ip route get 10.99.$x.1 >/tmp/p 2>&1; c=$?; rel
  case "$c $(cat /tmp/p)" in "2 RTNETLINK answers: Network unreachable"|"2 RTNETLINK answers: Host is unreachable") v=-;;
   "0 "*) set -- $(awk -v x=10.99.$x.1 '{ROTA}' /tmp/p); [ $# = 2 ] && {{ v=$1; d=$2; }};; esac
  [ $v != ! ] || t="saida=$c diz=$(diz)"; marca ip:$x $x "$t"
  R="$R $x=$v@$d"; case "$x $v@$d" in {casos}) r=$((r+1));; *) m="$m $x=$v@$d";; esac; done
 rel; lb=$u; [ "$e" = '{V}' ] && [ "$r" = {len(e['saltos'])} ]; }}
leitura() {{ echo "LEITURA $w $1 em=$la-$lb sessoes=$e$R"; }}
relogio ini; k=0; w=0; for x in v {D}; do eval F$x=; done
while :; do
 j=-; until olha; do prazo; k=$((k+1)); sleep 0.1; done
 leitura 1; R1="$e$R"; ini=$lb
 for j in {D}; do n=0
  while :; do n=$((n+1)); rel; echo "ENVIO $w $j $n em=$u"
   ping -I 10.99.{i}.1 -c 3 -i 0.2 -W 2 10.99.$j.1 >/tmp/p 2>&1; c=$?; rel
   q=$(awk -v s=10.99.{i}.1 -v x=10.99.$j.1 '{PING}' /tmp/p); case "$c $q" in "0 3/"[123]|"1 3/0"|"1 sem_rota") ;; *) q=-;; esac
   echo "SONDA $w $j $n $q em=$u saida=$c diz=$(tudo)"
   [ "$q" = 3/3 ] && break
   prazo; case $q in 3/*) ;; *) sleep 0.1;; esac; done; done
 j=-; ok=0; olha && ok=1; leitura 2
 [ $ok = 1 ] && [ "$e$R" = "$R1" ] && break
 w=$((w+1)); prazo
done
relogio fim
echo "CONTRATO_ESTRITO_OK voltas=$w ciclos=$k rotas_em=$ini fim_em=$la"
"""

def configuracao(s):
    """A configuracao de gerar.py, igual, mas com uma linha que identifica a espera interna que se esgotou."""
    t, n = re.subn(r'\|\| exit (1[123]);', r'|| espera \1;', s)
    if n != len(re.findall(r'\bexit\b', s)) or not n: raise SystemExit('saida desconhecida no roteiro de configuracao')
    return 'espera() { echo "CONTRATO_ESPERA $1"; exit $1; }\n'+t

cs = lambda s: int(s.replace('.', ''))*10**7  # /proc/uptime traz centesimos de segundo, truncados; devolve ns
GRAO = 10_000_000     # resolucao de /proc/uptime
TOL = 20_000_000      # folga ao conferir se a leitura do no cai dentro da chamada medida pelo executor
MINIMA = 2*GRAO       # janela observada que garante mais de 10 ms reais com os dois extremos truncados
FOLGA_RELOGIO = 1_000_000  # variacao aceita, durante a recriacao, na diferenca entre os dois relogios do hospedeiro
I, N, T, U = r'(0|[1-9]\d*)', r'(-|nenhuma|\d+(?:\.\d+){3}:[A-Za-z_()]+(?:,\d+(?:\.\d+){3}:[A-Za-z_()]+)*)', r'(?P<t1>\d+\.\d\d)', r'(?P<t2>\d+\.\d\d)'
LINHAS = {k: re.compile(v) for k, v in dict(
    RELOGIO=r'RELOGIO (ini|fim) boot=([0-9a-f-]{36}) desvio=(\S+)', LEITURA=rf'LEITURA {I} ([12]) em={T}-{U} sessoes={N}((?: \d+=\S+)*)',
    ENVIO=rf'ENVIO {I} {I} {I} em={T}', SONDA=rf'SONDA {I} {I} {I} (-|sem_rota|3/[0-3]) em={T} saida={I} diz=(.*)',
    INSTRUMENTO=rf'INSTRUMENTO {I} em={T} (vtysh|ip:\d+) (?:ok|(saida={I} diz=.*))',
    CONTRATO_ESTRITO_OK=rf'CONTRATO_ESTRITO_OK voltas={I} ciclos={I} rotas_em={T} fim_em={U}',
    CONTRATO_PRAZO=rf'CONTRATO_PRAZO volta={I} ciclos={I} em={T} sessoes={N} rotas={I} destino=(-|\d+) fora:((?: \d+=\S+)*)').items()}

def ler(x, e, desloca=0):
    """Percorre a saida do no na ordem em que o roteiro a escreve. Para na primeira linha que nao cabe.

    Devolve leituras, sondas concluidas, a sonda aberta (enviada e sem resultado), o desfecho ('ok', 'prazo' ou None),
    os relogios, os tempos na ordem, os erros de instrumento, o mais antigo ainda sem resposta valida ('erro') e os
    problemas. So a chamada interrompida pelo executor pode terminar no meio.
    """
    o = dict(leituras={}, sondas=[], aberta=None, desfecho=None, volta=0, rotas=None, fim=None, parou=None, relogio={}, tempos=[], erros=[], erro=None, problemas=[])
    erro = lambda m: o['problemas'].append(m); D = list(e['saltos']); f = lambda s: re.sub(r'eth(\d+)', lambda y: f'eth{int(y[1])-desloca}', s)
    aceita = {j: {f(s) for s in S} for j, S in e['saltos'].items()}
    V = ','.join(f'{v}:Established' for v in e['sessoes']) or 'nenhuma'  # todos os vizinhos previstos, e nenhum outro
    # instrumentos com erro aberto: o primeiro instante e texto do trecho, e o ultimo texto. A leitura e o prazo tem de dizer o mesmo
    ab = {}; mudos = lambda s, R: ({'vtysh'} if s == '-' else set()) | {f"ip:{y.split('=')[0]}" for y in R.split() if '=!@' in y}
    def novo(q, em, texto): o['erros'].append(dict(em=em, texto=f'{q} {texto}')); ab[q] = dict(ab.get(q) or o['erros'][-1], ultimo=texto)
    antes = [0, 0, []]  # ultimo tempo, ultimo tempo fora de INSTRUMENTO e os de INSTRUMENTO depois dele
    boa = lambda l: l['sessoes'] == V and list(l['rotas']) == D and all(l['rotas'][j] in aceita[j] for j in D)
    L = x['out'].split('\n'); resto = L.pop(); w = d = n = 0; vez = 'RELOGIO ini'
    if resto and not x.get('expirou'): erro('ultima linha cortada')
    for k, linha in enumerate(L, 1):
        tipo = linha.split(' ', 1)[0]; g = (m := LINHAS[tipo].fullmatch(linha)) and m.groups() if tipo in LINHAS else None
        ruim = lambda m: erro(f'linha {k}: {m}: {linha[:80]}')
        if g is None: ruim('formato invalido'); break
        if o['desfecho']: ruim('texto depois do desfecho'); break
        t = [cs(y) for q, y in sorted(m.groupdict().items()) if y] if tipo != 'CONTRATO_ESTRITO_OK' else []
        # as linhas INSTRUMENTO saem durante a leitura, antes da linha LEITURA que traz o inicio dela
        if t and (t != sorted(t) or t[-1] < antes[0] or t[0] < antes[tipo == 'LEITURA'] or tipo == 'LEITURA' and g[1] == '2' and antes[2] and antes[2][0] < t[0]): ruim('tempo recuou'); break
        o['tempos'] += t
        if t: antes = [t[-1], antes[1], antes[2]+t] if tipo == 'INSTRUMENTO' else [t[-1], t[-1], []]
        if tipo == 'RELOGIO' and vez == f'RELOGIO {g[0]}':
            o['relogio'][g[0]] = (g[1], g[2]); vez = 'LEITURA 1'; continue
        if tipo == 'RELOGIO' and g[0] == 'fim' and vez == 'LEITURA 1' and w and igual: o['relogio']['fim'] = (g[1], g[2]); w -= 1; vez = 'OK'; continue
        if tipo == 'LEITURA' and vez == f'LEITURA {g[1]}' and int(g[0]) == w:
            R = [y.split('=', 1) for y in g[5].split()]; l = dict(de=t[0], ate=t[1], sessoes=None if g[4] == '-' else g[4], rotas=dict(R)); o['leituras'][w, int(g[1])] = l
            if len(R) != len(l['rotas']): ruim('destino repetido'); break
            if mudos(g[4], g[5]) != set(ab): ruim('leitura e erros de instrumento nao combinam'); break
            if g[1] == '1':
                if w and igual: ruim('volta repetida sem motivo'); break
                if not boa(l): ruim('leitura 1 fora do previsto'); break
                d = n = 0; vez = 'ENVIO'
            else: A = o['leituras'][w, 1]; igual = boa(l) and (A['sessoes'], A['rotas']) == (l['sessoes'], l['rotas']); w += 1; vez = 'LEITURA 1'
            continue
        if tipo == 'INSTRUMENTO' and int(g[0]) == w and (vez == 'LEITURA 2' or vez == 'LEITURA 1' and not (w and igual)) and (g[2] == 'vtysh' or g[2][3:] in D) and g[3] != ab.get(g[2], {}).get('ultimo'):
            if g[3] is None: del ab[g[2]]
            else: novo(g[2], t[0], g[3])
            continue
        if tipo == 'ENVIO' and vez == 'ENVIO' and (int(g[0]), g[1], int(g[2])) == (w, D[d], n+1): n += 1; o['aberta'] = (w, D[d], n); vez = 'SONDA'; continue
        if tipo == 'SONDA' and vez == 'SONDA' and (int(g[0]), g[1], int(g[2])) == (w, D[d], n):
            # o resultado gravado tem de ser o que o texto inteiro do ping e o codigo de saida dizem
            q = sonda(g[6], f"10.99.{x['no']}.1", f'10.99.{D[d]}.1'); q = q if g[5] == ('0' if q in ('3/1', '3/2', '3/3') else '1') else '-'
            if g[3] != q: ruim('resultado, texto e saida do ping nao combinam'); break
            o['aberta'] = None; defeito = q == '-'; tx, rx = map(int, q.split('/')) if '/' in q else (None, None)
            o['sondas'].append(dict(volta=w, destino=D[d], n=n, tx=tx, rx=rx, em=t[0], defeito=defeito)); vez = 'ENVIO'
            if defeito: novo(f'ping:{D[d]}', t[0], f'saida={g[5]} diz={g[6]}')
            else: ab.pop(f'ping:{D[d]}', None)
            if (tx, rx) == (3, 3): d += 1; n = 0; vez = 'ENVIO' if d < len(D) else 'LEITURA 2'
            continue
        # o prazo so e consultado depois de leitura recusada, de sonda incompleta ou de volta descartada
        if tipo == 'CONTRATO_PRAZO' and int(g[0]) == w and (vez == 'LEITURA 1' and g[5] == '-' and not (w and igual) and mudos(g[3], g[6]) == set(ab) or vez == 'ENVIO' and n and g[5] == D[d]): o |= dict(desfecho='prazo', volta=w, parou=t[0]); continue
        if tipo == 'CONTRATO_ESTRITO_OK' and vez == 'OK':
            A, B = o['leituras'][w, 1], o['leituras'][w, 2]
            if (int(g[0]), cs(g[2]), cs(g[3])) != (w, A['ate'], B['de']): ruim('marcos ou volta diferentes das leituras'); break
            o |= dict(desfecho='ok', volta=w, rotas=A['ate'], fim=B['de']); continue
        ruim(f'fora de ordem, esperava {vez}'); break
    o['tempos'].sort(); o['erro'] = min(ab.values(), key=lambda y: y['em'], default=None); return o

def suspenso(R):
    """Diferenca entre o relogio de /proc/uptime (conta suspensao) e o do executor, medida antes e depois. (ns, problema)"""
    if len(R or []) < 2: return 0, 'relogio do hospedeiro sem medida antes e depois'
    v = [x['suspenso_ns'] for x in R]
    if len({(x['boot'], x['desvio']) for x in R}) > 1 or max(v)-min(v) > FOLGA_RELOGIO: return 0, 'relogio do hospedeiro mudou durante a recriacao'
    return sorted(v)[len(v)//2], None

def validar(x, e, desloca, R):
    """Problemas na saida gravada de um no, qualquer que seja o desfecho, sem confiar na aprovacao do roteiro."""
    o = ler(x, e, desloca); p = list(o['problemas']); s, erro = suspenso(R)
    if erro: return p+[erro]
    # mesmo boot_id e mesmo desvio de espaco de tempo: o no le o relogio do mesmo kernel, sem deslocamento
    for q, v in o['relogio'].items():
        if v != (R[0]['boot'], R[0]['desvio']): p.append(f'relogio {q} incompativel com o do hospedeiro')
    if o['tempos'] and not x['t0']-TOL <= o['tempos'][0]-s <= o['tempos'][-1]-s <= x['t1']+TOL: p.append('marcos de tempo fora da chamada')
    if not x.get('expirou') and not p and o['desfecho'] != {0: 'ok', PRAZO: 'prazo'}.get(x['rc']): p.append(f"saida {x['rc']} com desfecho {o['desfecho']}")
    # quem mede ainda falhava quando o registro acabou: nao se sabe se a rede estava pronta
    if not p and o['erro']: p.append(f"instrumento: {o['erro']['texto']}")
    return p

def conjunta(r):
    """Janela em que as leituras de todos os nos valem ao mesmo tempo: da ultima leitura 1 concluida a primeira leitura 2
    iniciada. O truncamento pode tirar ate GRAO da janela observada; janela_garantida_s ja o desconta."""
    s = suspenso(r['relogio'])[0]; o = [ler(x, r['esperado'][x['no']], r['fluxo'] == 'kathara') for x in r['verif']]
    a, b = max(x['rotas'] for x in o), min(x['fim'] for x in o)
    return dict(rotas_ns=a-s, janela_comum_s=(b-a)/1e9, janela_garantida_s=max(0, b-a-GRAO)/1e9)

def contar(rodadas, E, desloca=0):
    """Sondas e reinicios de todas as rodadas e voltas. Interrompida e a sonda enviada sem resultado gravado. No cujo registro
    e invalido ou acaba sem desfecho entra em nos_contagem_incompleta: o que falta nele e desconhecido, nao zero.
    sem_rota e defeituosa sao tentativas sem resumo do ping; leituras_defeituosas, os erros distintos de vtysh e ip."""
    c = dict(rodadas=len(rodadas), voltas_descartadas=0, trocas_entre_leituras=0, tentativas=0, completas=0, parciais=0, nulas=0, sem_rota=0, defeituosas=0, interrompidas=0, leituras_defeituosas=0, nos_contagem_incompleta=0)
    for x in (x for r in rodadas for x in r):
        o = ler(x, E[x['no']], desloca); L = o['leituras']; c['interrompidas'] += o['aberta'] is not None; c['nos_contagem_incompleta'] += bool(o['problemas']) or not o['desfecho']
        for (w, q), l in L.items():
            if q == 2: c['trocas_entre_leituras'] += (l['sessoes'], l['rotas']) != (L[w, 1]['sessoes'], L[w, 1]['rotas']); c['voltas_descartadas'] += (w+1, 1) in L or o['desfecho'] == 'prazo' and o['volta'] == w+1
        c['leituras_defeituosas'] += sum(not y['texto'].startswith('ping:') for y in o['erros'])
        for y in o['sondas']: c['tentativas'] += 1; c['defeituosas' if y['defeito'] else 'sem_rota' if y['tx'] is None else 'nulas' if not y['rx'] else 'completas' if (y['tx'], y['rx']) == (3, 3) else 'parciais'] += 1
    return c

FASES = [('criar', 'inicio', 'retorno'), ('conf', 'retorno', 'configurado'), ('verif', 'configurado', 'verificado')]
# O que cada fluxo responde, com saida 1, quando o no pedido ainda nao existe. So vale a resposta inteira, com o nome do no
# pedido. Servico fora do ar, falta de permissao, prazo do cliente e no parado nao entram: se durarem ate o prazo, sao falha,
# com o texto gravado. Conferir no teste do par, completar e congelar antes da calibracao, nunca depois.
DOCKER = r'(?:Error response from daemon|Error): No such container: {}'
KUBE = r'Error from server \(NotFound\): {} not found', r'error: unable to upgrade connection: container not found \("{n}"\)', r'Error from server \(BadRequest\): pod {} does not have a host assigned'
AUSENTE = dict(clab=[DOCKER.format('clab-p34clab-{n}')], netlab=[DOCKER.format('clab-p34netlab-{n}')], kathara=['CONTRATO_CONSULTA vazia {n}'],
    kne=[KUBE[0].format('pods "{n}"'), KUBE[1], KUBE[2].format('{n}')], c9s=[KUBE[0].format(r'deployments\.apps "p34c9s-{n}"'), KUBE[1], KUBE[2].format('p34c9s-{n}-[0-9a-z-]+'), DOCKER.format('{n}')])
# linhas que o kubectl acrescenta a qualquer resposta
KUBECTL = re.compile(r'Defaulted container "[^"]+" out of: .*|command terminated with exit code 1')

def ausente(fluxo, no, y):
    """A resposta ao teste de acesso diz que este no ainda nao existe?"""
    L = [l.strip() for l in y['err'].splitlines() if l.strip()]
    if fluxo in ('kne', 'c9s'): L = [l for l in L if not KUBECTL.fullmatch(l)]
    return y['rc'] == 1 and not y['expirou'] and len(L) == 1 and any(re.fullmatch(p.replace('{n}', f'n{no}'), L[0]) for p in AUSENTE[fluxo])

def acesso_falho(x, fluxo):
    """Primeiro erro de acesso depois da ultima resposta de no ausente, ou None. Chamada sem resposta nao decide nada."""
    erro = None
    for y in x.get('acessos', []):
        if ausente(fluxo, x['no'], y): erro = None
        elif not y['expirou']: erro = erro or y
    return erro

def causa(f, x, fim, fluxo='clab'):
    """Por que a chamada nao terminou bem: ('falha' | 'interna' | 'teto' | None, motivo). Usa o que foi gravado, nao so o codigo.

    Quem interrompe por prazo e o executor, que grava 'expirou'. O codigo 124 vindo do proprio processo e falha."""
    rc = x['rc']
    if x.get('expirou'):
        if x['t1'] < fim-1_000_000: return 'falha', 'interrompida antes do prazo comum'  # 1 ms de arredondamento do tempo limite
        if x.get('etapa') == 'acesso' and (y := acesso_falho(x, fluxo)): return 'falha', f"acesso ao no: saida {y['rc']}, {y['err'][-160:]!r}"
        return 'teto', 'prazo comum esgotado'
    if not rc: return ('teto', 'terminou depois do prazo') if x['t1'] > fim else (None, None)
    if f == 'conf' and rc in (11, 12, 13) and x['out'].split('\n')[-2:] == [f'CONTRATO_ESPERA {rc}', '']: return 'interna', f'saida {rc}'
    if f == 'verif' and rc == PRAZO: return 'teto', 'prazo comum esgotado'  # o registro foi reconferido por validar
    return 'falha', f'saida {rc}'

def julgar(r, externo=True):
    """Situacao da recriacao a partir do bruto: (situacao, fase, problemas). Usada pelo executor e pela analise.

    Ordem: falha, censura_interna, censura_teto, sem_janela, aprovada. Erro real ou evidencia invalida prevalece sobre
    prazo, e prazo vale tambem para quem saiu com zero: o fim de cada chamada e o da fase nao podem passar do limite.
    'sem_janela': todos os nos aprovaram, mas nao ao mesmo tempo. 'pendente': a fase ainda nao terminou.
    externo=False julga uma rodada anterior isolada; a conta das rodadas e das referencias so cabe no registro inteiro.
    """
    M = r['marcos']; no = lambda x: x.get('no', '-'); K = r['fluxo'] == 'kathara'
    if 'inicio' not in M or M.get('base0', M['inicio']) > M['inicio']: return 'falha', 'criar', {'fase': ['inicio ausente ou antes da base']}
    for f, a, b in FASES:
        if b not in M or f not in r: return 'pendente', f, {}
        xs = r[f] if isinstance(r[f], list) else [r[f]]; fim = M[a]+int(r['teto_s']*1e9); prob = {}
        if f != 'criar' and sorted(x['no'] for x in xs) != list(range(r['nos'])): return 'falha', f, {'-': ['nos ausentes ou repetidos']}
        C = {no(x): causa(f, x, fim, r['fluxo']) for x in xs}
        for x in xs:
            p = [C[no(x)][1]] if C[no(x)][0] == 'falha' else []
            if not M[a] <= x['t0'] <= x['t1'] <= M[b]: p.append('chamada fora da fase')
            if f == 'verif' and (x['rc'] in (0, PRAZO) or x.get('expirou')): p += validar(x, r['esperado'][x['no']], K, r.get('relogio'))
            if p: prob[no(x)] = p
        if f == 'verif':
            # cada rodada repetida tem de ser integra e sem janela, dentro da mesma fase e antes da seguinte
            A = r.get('verif_anteriores') or []; R = r.get('relogio') or []
            # uma referencia antes da base e uma por rodada, e rodadas numeradas desde zero: nenhuma pode sumir
            if externo and len(R) != len(A)+2: prob['rodadas'] = [f'{len(A)+1} rodadas com {len(R)} referencias de relogio']
            elif externo and any(x.get('rodada') != k for k, y in enumerate(A+[xs]) for x in y): prob['rodadas'] = ['numeracao das rodadas incompleta ou fora de ordem']
            for k, (y, z) in enumerate(zip(A, A[1:]+[xs])):
                s = julgar(dict(r, verif=y, verif_anteriores=[], relogio=R[:k+2], marcos=dict(M, verificado=max((x['t1'] for x in y), default=0))), False)
                if s[0] != 'sem_janela': prob[f'rodada {k}'] = [f'era {s[0]}, nao sem_janela', s[2]]
                elif max(x['t1'] for x in y) > min(x['t0'] for x in z): prob[f'rodada {k}'] = ['invade a rodada seguinte']
        if prob: return 'falha', f, prob
        if q := {i: [m] for i, (c, m) in C.items() if c == 'interna'}: return 'censura_interna', f, q
        q = {i: [m] for i, (c, m) in C.items() if c == 'teto'}
        if M[b] > fim: q['fase'] = [f'terminou {(M[b]-fim)/1e9:.9f} s depois do prazo']
        if q: return 'censura_teto', f, q
    c = conjunta(r)
    if round(c['janela_comum_s']*1e9) < MINIMA: return 'sem_janela', 'verif', {'conjunto': [f"janela comum de {c['janela_comum_s']:.2f} s"]}
    return 'aprovada', None, {}

def encadeamento(r):
    """Marcos gravados depois do julgamento. Sem isso, mudar 'pronto' mudaria o tempo sem mexer na evidencia."""
    M = r['marcos']; p = []; v = [M.get(k) for k in ('verificado', 'pronto', 'regime1', 'limpeza0', 'limpeza1')]
    if not r['ok']: return ['pronto gravado sem aprovacao'] if 'pronto' in M else []
    if None in v: return ['marco final ausente']
    if v[0] != v[1]: p.append('pronto diferente do fim da verificacao')
    if v != sorted(v) or v[2]-v[1] < 20*10**9: p.append('marcos finais fora de ordem ou regime curto')
    return p

def observado(r, sit, fase, prob):
    """Instante (ns, relogio do executor) ate o qual a falta de prontidao foi de fato observada, ou em que a falha apareceu.

    Censura: o ultimo instante observado entre os nos que nao terminaram, nunca alem do prazo. O no que desistiu conta ate a
    sua ultima leitura do relogio, nao ate o teto nominal nem ate o registro. Falha: o fim da primeira chamada com problema.
    No acesso e nos instrumentos, e o primeiro erro do trecho que durou ate o fim, nao o fim da espera."""
    M = r['marcos']; F = {f: (a, b) for f, a, b in FASES}
    if fase not in F or fase not in r or F[fase][1] not in M: return None
    a, b = F[fase]; xs = r[fase] if isinstance(r[fase], list) else [r[fase]]; fim = M[a]+int(r['teto_s']*1e9); s = suspenso(r.get('relogio'))[0]; q = [x for x in xs if x.get('no', '-') in prob]
    def quando(x):
        p = prob[x.get('no', '-')]; so = p[0] if len(p) == 1 else ''
        t = acesso_falho(x, r['fluxo'])['fim1'] if so.startswith('acesso ao no') else ler(x, r['esperado'][x['no']], r['fluxo'] == 'kathara')['erro']['em']-s if so.startswith('instrumento:') else x['t1']
        return max(x['t0'], min(t, x['t1']))
    if sit == 'falha': return min(map(quando, q), default=M[b])
    if sit == 'sem_janela' or not q: return min(M[b], fim)
    parou = lambda x: ler(x, r['esperado'][x['no']], r['fluxo'] == 'kathara')['parou'] if fase == 'verif' and x['rc'] == PRAZO else None
    return max(min(p-s if (p := parou(x)) is not None else x['t1'], fim) for x in q)

if __name__ == '__main__':
    for d in sorted(Path(sys.argv[1]).iterdir()):
        if not (d/'topologia.json').exists(): continue
        t = json.loads((d/'topologia.json').read_text()); E = esperado(t['nos'], t['enlaces'])
        (d/'esperado.json').write_text(json.dumps(E, indent=1))
        for i, e in enumerate(E): (d/f'estrito-n{i}.sh').write_text(roteiro(i, e)); (d/f'confe-n{i}.sh').write_text(configuracao((d/f'conf-n{i}.sh').read_text()))
        c = [len(S) for e in E for S in e['saltos'].values()]; print(d.name, 'pares', len(c), 'com empate', sum(x > 1 for x in c))
