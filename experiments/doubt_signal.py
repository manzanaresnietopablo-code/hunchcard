"""¿Ayuda una señal interna de 'duda' (memoria de errores recientes) a decidir cuándo preguntar?
Mundo: la persona está en 1 de 4 estados ocultos; la IA ve 1-3 pistas. En épocas claras cada pista acierta
el 85 %, en épocas confusas el 40 %. La IA no sabe en qué época está; su modelo supone el promedio.
Puntos: acertar +1, fallar -1 (o -5 si es delicado, 20 %), preguntar +0,7 (acierta pagando 0,3 de molestia)."""
import numpy as np, itertools, json
HI,LO,ASK=.85,.40,.7
def world(rng,n,T,kind):
    if kind=='cambiante':
        sw=rng.random((n,T))<.04; reg=(np.cumsum(sw,1)+rng.integers(0,2,(n,1)))%2
        r=np.where(reg==0,HI,LO); assumed=(HI+LO)/2
    else: r=np.full((n,T),(HI+LO)/2); assumed=(HI+LO)/2
    h=rng.integers(0,4,(n,T)); k=rng.integers(1,4,(n,T)); risk=rng.random((n,T))<.2
    ok=rng.random((n,T,3))<r[...,None]; other=(h[...,None]+rng.integers(1,4,(n,T,3)))%4
    s=np.where(ok,h[...,None],other)
    cnt=np.zeros((n,T,4))
    for c in range(3):
        m=k>c
        for v in range(4): cnt[...,v]+=m&(s[...,c]==v)
    def post(rr):
        rr=np.asarray(rr); L=np.log(rr/((1-rr)/3)); p=np.exp(cnt*(L[...,None] if L.ndim else L)); return p/p.sum(-1,keepdims=True)
    p=post(assumed); p=p+rng.random(p.shape)*1e-9
    g=p.argmax(-1); conf=p.max(-1); pt=post(r); ct=np.take_along_axis(pt,g[...,None],-1)[...,0]
    return dict(ok=g==h,conf=conf,true=ct,risk=risk)
def pay(w,ask): 
    act=np.where(w['ok'],1.,np.where(w['risk'],-5.,-1.)); return np.where(ask,ASK,act)
def fixed(w,a,b): return pay(w,w['conf']<np.where(w['risk'],b,a))
def nervous(w,a,b,k,lam,cap=True):
    n,T=w['ok'].shape; d=np.full(n,.3); ask=np.zeros((n,T),bool)
    for t in range(T):
        th=np.where(w['risk'][:,t],b,a)+k*(d-.3)
        ask[:,t]=w['conf'][:,t]<th
        e=~w['ok'][:,t]            # al actuar ve el resultado; al preguntar ve si su idea era buena
        d = (1-lam)*d+lam*e if cap else d+lam*e
    return pay(w,ask),ask
def oracle(w): 
    ev=w['true']-(1-w['true'])*np.where(w['risk'],5,1); return pay(w,ev<ASK)
out={}
grid=np.round(np.arange(.3,1.21,.1),2)
for kind in('cambiante','estable'):
    tr=world(np.random.default_rng(1),400,200,kind); te=world(np.random.default_rng(2),4000,200,kind)
    f=max(((fixed(tr,a,b).mean(),a,b) for a in grid for b in grid))
    nv=max(((nervous(tr,a,b,k,l)[0].mean(),a,b,k,l) for a in grid for b in grid for k in(0,.5,1,1.5,2,3) for l in(.05,.1,.2,.3)))
    R={'nunca':pay(te,np.zeros_like(te['ok'])),'siempre':pay(te,np.ones_like(te['ok'])),'fija':fixed(te,*f[1:]),
       'nervioso':nervous(te,*nv[1:])[0],'sinfreno':nervous(te,*nv[1:],cap=False)[0],'ideal':oracle(te)}
    askr={'fija':(te['conf']<np.where(te['risk'],f[2],f[1])).mean(),'nervioso':nervous(te,*nv[1:])[1].mean(),'sinfreno':nervous(te,*nv[1:],cap=False)[1].mean()}
    o={}
    for name,x in R.items():
        m=x.mean(1)*100; o[name]=(round(m.mean(),1),round(1.96*m.std()/len(m)**.5,2))
    diff=(R['nervioso']-R['fija']).mean(1)*100
    out[kind]=dict(params_fija=f[1:],params_nerv=nv[1:],puntos_por_100=o,pregunta={k:round(float(v),3) for k,v in askr.items()},dif=(round(diff.mean(),2),round(1.96*diff.std()/len(diff)**.5,2)),gana=round(float((diff>0).mean()),3))
print(json.dumps(out,indent=1,default=float))
