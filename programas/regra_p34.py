"""Entradas auditadas, durações e pior resolução da máquina em ns inteiros."""
from fractions import Fraction as F
from math import comb, inf

FLUXOS=('kne','containerlab','netlab','clabernetes')
MAQUINAS=('metal','vm')


def mediana(linhas,res):
    if len(linhas)!=24 or type(res)!=int or res<=0:
        raise ValueError('cobertura ou resolução')
    a,b=[],[]
    for x in linhas:
        if x is None:  # falha sem tempo definido
            return 0,inf
        l,h=x
        if type(l)!=int or l<0 or (h!=inf and (type(h)!=int or h<l)):
            raise ValueError('tempo')
        a.append(max(0,l-2*res))
        b.append(h+2*res)
    return sum(sorted(a)[11:13]),sum(sorted(b)[11:13])  # dobro da mediana


def sinais(dupla):
    if set(dupla)!=set(MAQUINAS): raise ValueError('máquinas')
    t={}
    for m,(res,grade) in dupla.items():
        if set(grade)!=set(FLUXOS): raise ValueError('ferramentas')
        for f in FLUXOS:
            retorno,pronto=grade[f]
            t[m,f]=mediana(retorno,res),mediana(pronto,res)
    out={}
    for f in FLUXOS:
        a,b=t['metal',f][1],t['vm',f][1]
        out[f]=int(a[0]>b[1])-int(b[0]>a[1])
    for m in MAQUINAS:
        r,p=t[m,'clabernetes']
        out[m]=int(all(r[1]<t[m,f][0][0] and p[0]>t[m,f][1][1] for f in FLUXOS[:-1]))
    return out


def pvalor(k,bilateral):
    return min(F(1),F((1+int(bilateral))*sum(comb(30,i) for i in range(k,31)),2**30))


def avaliar(dados,ids):
    if len(ids)!=30 or len(set(ids))!=30 or set(ids)!=set(dados): raise ValueError('duplas')
    s=[sinais(x) for x in dados.values()]
    out={}
    for chave in FLUXOS+MAQUINAS:
        v=[x[chave] for x in s]
        pos,neg=v.count(1),v.count(-1)
        p=pvalor(max(pos,neg),chave in FLUXOS)
        out[chave]=(pos,neg,v.count(0),p,p<=F(1,120))
    return out


if __name__=='__main__':
    for bi in (True,False):
        print('bilateral' if bi else 'unilateral',next(k for k in range(31) if pvalor(k,bi)<=F(1,120)))
    def grade(d):
        def coluna(x): return [(x,x)]*24
        return (1,{f:(coluna(50 if f==FLUXOS[-1] else 100),coluna(d+(500 if f==FLUXOS[-1] else 300))) for f in FLUXOS})
    dupla={'metal':grade(10),'vm':grade(0)}
    assert all(v[-1] for v in avaliar(dict.fromkeys(range(30),dupla),range(30)).values())
    dupla['metal']=grade(0)
    assert not any(sinais(dupla)[f] for f in FLUXOS)
    dupla['metal'][1]['kne'][0][0]=None
    assert sinais(dupla)['metal']==0
    assert mediana([(0,inf)]*24,1)==(0,inf)
