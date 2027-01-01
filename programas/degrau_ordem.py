"""Pior caso do medidor nos dois testes do Clabernetes: retorna primeiro e fica pronto por ultimo. Descritivo, feito depois de abrir os resultados."""
import os,sys,statistics as st
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,os.environ['O']+'/p34-artigo')
from degrau import um,FL
if __name__=='__main__':
    A=defaultdict(list)
    with Pool(3) as p:
        for x in p.imap_unordered(um,map(str,Path(os.environ['D']).glob('n*/*/serie/[0-9]*.json')),64):
            if x and x[1] in('vm','metal'): A[x[:3]].append(x[3])
    for c in('metal','vm'):
        B=sorted({k[0] for k in A if k[1]==c and all(len(A[k[0],c,f])==24 for f in FL)}); n=[0]*6; mr=[]; mp=[]
        for b in B:
            hi=lambda f,k:st.median(y[k][0] for y in A[b,c,f]); lo=lambda f,k:st.median(y[k][0]-y[k][1] for y in A[b,c,f]); O=FL[:3]
            r=min(hi(f,'retorno') for f in O)-hi('c9s','retorno'); q=hi('c9s','pronta')-max(hi(f,'pronta') for f in O)
            R=min(lo(f,'retorno') for f in O)-hi('c9s','retorno'); Q=lo('c9s','pronta')-max(hi(f,'pronta') for f in O)
            n=[a+b_ for a,b_ in zip(n,(r>0,q>0,r>0 and q>0,R>0,Q>0,R>0 and Q>0))]; mr.append(R); mp.append(Q)
        print(c,'duplas',len(B),'medido ret/pronta/ambos',n[:3],'pior caso ret/pronta/ambos',n[3:],'menor margem s',round(min(mr),3),round(min(mp),3))
