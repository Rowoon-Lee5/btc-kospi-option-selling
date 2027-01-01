"""BTC/K200 own replay (no import of engine/analyze), cost attribution, alternative metrics."""
from r1 import *
Bk,Kk=(pickle.load(open(O/f"inputs_{n}.pkl","rb")) for n in ("btc","k200"))
N=norm.cdf
def dl(F,K,s,T): v=s*math.sqrt(T);return 2*N(math.log(F/K)/v+v/2)-1
def st(F,K,s,T): v=s*math.sqrt(T);d=math.log(F/K)/v+v/2;return F*(2*N(d)-1)-K*(2*N(d-v)-1)
def rb(r,c):
    X,U,tm,K,s=r["X"],r["U"],r["times"],r["K"],r["sigma"];rec=sum(r["prem"])*X[0];h=f=0;n=0;turn=0
    for i in range(len(tm)-1):
        m=U[i]*dl(U[i],K,s,tm[i]);turn+=abs(m-n);n=m;h+=n*(1/X[i]-1/X[i+1])*X[i+1];f+=n*r["funding"][i]
    turn+=abs(n);S=r["settle"];g=rec-abs(S-K)+h
    of=sum(min(c["btc_opt"],c["btc_cap"]*q) for q in r["prem"])*X[0];sf=min(c["btc_set"],c["btc_cap"]*abs(S-K)/S)*S
    vega=(st(r["Fw"],K,s+.01,tm[0])-st(r["Fw"],K,s-.01,tm[0]))/2
    return dict(key=f"{r['week']:%Y-%m-%d}",rec=rec,X0=X[0],gross=g,opt=of,sett=sf,perp=turn*c["btc_perp"],slip=c["slip_week"]*rec,fund=f,vega=vega)
def rk(r,c):
    S,f,tm,K,s,U=r["X"],r["fut"],r["times"],r["K"],r["sigma"],r["U"];rec=sum(r["prem"]);h=fc=0;q=0
    for i in range(len(tm)-1):
        m=dl(U[i],K,s,tm[i])*U[i]/f[i];fc+=abs(m-q)*(f[i]*c["k_fut"]+.05*c["k_ticks"]);q=m;h+=q*(f[i+1]-f[i])
    fc+=abs(q)*(f[-1]*c["k_fut"]+.05*c["k_ticks"])
    sl=sum(.05 if p>=10 else .01 for p in r["prem"])*c["k_ticks"];vega=(st(r["Fw"],K,s+.01,tm[0])-st(r["Fw"],K,s-.01,tm[0]))/2
    return dict(key=f"{pd.Timestamp(r['week'])+pd.Timedelta(days=1):%Y-%m-%d}",rec=rec,X0=S[0],gross=rec-abs(r["settle"]-K)+h,opt=rec*c["k_opt"],fut=fc,slip=sl,vega=vega,vol=min(r["vol"]))
c=C["base"]
b=pd.DataFrame([rb(r,c) for r in Bk if r["kind"]=="매주"]).set_index("key").sort_index();k=pd.DataFrame([rk(r,c) for r in Kk if r["kind"]=="매주"]).set_index("key").sort_index()
b["net"]=b.gross-b[["opt","sett","perp","slip","fund"]].sum(axis=1);k["net"]=k.gross-k[["opt","fut","slip"]].sum(axis=1)
print("max |mine-ret|",abs(b.net/b.rec-ser("BTC","2020","2027")).max(),abs(k.net/k.rec-ser("K200","2020","2027")).max())
b6,k6=b,k;b=b[b.index<="2025-12-26"];k=k[k.index<="2025-12-26"]
print("K200 min(vol) quantiles 2020-25",k.vol.quantile([0,.05,.1,.25,.5]).to_dict(),"<10:",(k.vol<10).sum(),"<100:",(k.vol<100).sum(),"| 2026",k6[k6.index>="2026"].vol.median())
for th in (10,50,100): z=k[k.vol>=th];print(" K200 vol>=",th,len(z),{a:round(v,4) for a,v in ci(z.net/z.rec).items() if a in("m","lo","hi")})
cc=["opt","sett","perp","slip","fund"];z=b[cc].div(b.rec,axis=0)*100
print("== 6 BTC cost",z.mean().round(3).to_dict(),"total",z.sum(axis=1).mean().round(3),"ex-funding",z[cc[:4]].sum(axis=1).mean().round(3));print("aggregate",(b[cc].sum()/b.rec.sum()*100).round(3).to_dict());print(z.assign(y=z.index.str[:4]).groupby("y").mean().round(2).to_string())
print("gross %.4f net %.4f recv/X %.4f median recv/X %.4f"%((b.gross/b.rec).mean(),(b.net/b.rec).mean(),(b.rec/b.X0).mean(),(b.rec/b.X0).median()))
for s in (0,.5,1,1.3,1.5,2,3): q=ci((b.net+b.slip-s/100*b.rec)/b.rec);print(" slip %.1f%% net %.4f [%.3f %.3f]"%(s,q["m"],q["lo"],q["hi"]))
z=k[["opt","fut","slip"]].div(k.rec,axis=0)*100;print("K200 cost",z.mean().round(3).to_dict(),z.sum(axis=1).mean().round(3))
def alt(b,k,tag):
    M={};kp=("m","lo","hi","t","psym")
    def rs(u,w,nm):
        u=np.asarray(u);w=np.asarray(w);I=idx(len(u),4,10000,np.random.default_rng(5));v=u[I].sum(1)/w[I].sum(1);e=u.sum()/w.sum();M[nm]=dict(m=e,lo=np.quantile(v,.025),hi=np.quantile(v,.975),t=e/nw((u-e*w)/w.mean()))
    t=lambda s,nm:M.__setitem__(nm,{a:v for a,v in ci(s).items() if a in kp}|{"sharpe":s.mean()/s.std()*52**.5})
    for n,x in (("BTC",b),("K200",k)):
        t(x.net/x.rec,n+" ratio(main)");rs(x.net/x.X0,x.rec/x.X0,n+" sum/sum equal notional");rs(x.net,x.rec,n+" sum/sum 1 unit")
        t(x.net/x.X0*100,n+" %notional/wk");t(x.net/x.vega,n+" volpts net");t(x.gross/x.vega,n+" volpts gross");t(x.gross/x.X0*100,n+" %notional gross")
    t((b.net/b.rec-k.net/k.rec).dropna(),"diff ratio");t(((b.net/b.X0-k.net/k.X0)*100).dropna(),"diff %notional");t((b.net/b.vega-k.net/k.vega).dropna(),"diff volpts")
    print("== 4",tag);print(pd.DataFrame(M).T.round(4).to_string())
alt(b,k,"2020-2025");alt(b6,k6,"incl 2026")
x=b.net/b.rec;q=ci(x);print("ann Sharpe %.3f CI-ish [%.2f %.2f]"%(x.mean()/x.std()*52**.5,q["lo"]/x.std()*52**.5,q["hi"]/x.std()*52**.5))
y=x[x.index<="2024-04-05"];print("BTC to 2024-04-05",len(y),"sharpe",y.mean()/y.std()*52**.5,"LS cost(opt 0.5% slip) sharpe",(lambda w:w.mean()/w.std()*52**.5)(((b.net+b.slip-.005*b.rec)/b.rec)[y.index]))
h=ser("BTC",v="비트코인 8시간 헤지");h=h[h.index<="2024-04-05"];print("8h hedge to 2024-04 sharpe",h.mean()/h.std()*52**.5)
