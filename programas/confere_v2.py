"""Confere na serie: comandos por criacao, ordem ao fim da configuracao e no confirmado, soma das pausas nominais."""
import json,sys,statistics as st
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from degrau import folga
FL=('clab','kne','netlab','c9s')
def um(p):
    r=json.loads(Path(p).read_text());M=r['marcos'];b,c=Path(p).parts[-4:-2]
    if 'confirmado' not in M: return None
    C=[r['criar'],*r['chamadas']];v=[x for x in C if x['t0']>=M['inicio']-1e6 and x['t1']<=M['confirmado']+1e6]
    return b,c,r['fluxo'],len(v),sum(folga(x['t1']-x['t0']) for x in v),(M['configurado']-M['inicio'])/1e9,(M['confirmado']-M['inicio'])/1e9,Path(p).name
if __name__=='__main__':
    with Pool(3) as q: X=[x for x in q.imap_unordered(um,map(str,Path(sys.argv[1]).glob('n*/*/serie/[0-9]*.json')),64) if x and x[1] in('vm','metal')]
    print('criacoes',len(X),'min',min(X,key=lambda x:x[3]),'max',max(X,key=lambda x:x[3]))
    A=defaultdict(list)
    for x in X:A[x[:3]].append(x)
    for c in('vm','metal'):
        B=[b for b in {k[0] for k in A} if all(len(A[b,c,f])==24 for f in FL)];ig=0;o=defaultdict(int)
        for b in B:
            a,z=[sorted(FL,key=lambda f:st.median(x[i] for x in A[b,c,f])) for i in(5,6)];ig+=a==z;o[tuple(z)]+=1
        print(c,'completas',len(B),'ordem igual',ig,dict(o))
        for f in FL:print(' ',f,'soma mediana das pausas',round(st.median(st.median(x[4] for x in A[b,c,f]) for b in B),3))
