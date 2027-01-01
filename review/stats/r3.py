"""Gross (before funding) CI; Sharpe decomposition vs Lucic-Sepp; skew-robust checks."""
from r1 import *
G=ser("BTC",col="gross");f=lambda x:{a:round(float(v),4) for a,v in ci(x).items() if a in("m","t","lo","hi","psym","peq")}
print("BTC gross before funding+fees",f(G));print("K200 gross",f(ser("K200",col="gross")))
g=(G-ser("K200",col="gross")).dropna();print("diff gross",f(g))
sh=lambda x:x.mean()/x.std()*52**.5
rows=[]
for v in ("기본","비용 낮음","비용 0","비트코인 8시간 헤지"):
    for a,b,l in (("2020","2025-12-26","full"),("2020","2024-04-05","to2024-04"),("2024-04-06","2025-12-26","after")):
        r=ser("BTC",a,b,v);w=ser("BTC",a,b,v,"recv");n=r*w;rows.append((v,l,len(r),sh(r),sh(n),sh(n)-1.96/(len(r)/52)**.5,sh(n)+1.96/(len(r)/52)**.5))
        if v=="비트코인 8시간 헤지":
            r2=r+.01;rows.append((v+" slip0.5%",l,len(r),sh(r2),sh(r2*w),0,0))
print(pd.DataFrame(rows,columns=["var","period","n","Sharpe ratio-metric","Sharpe notional","lo","hi"]).round(2).to_string())
w=ser("BTC",col="recv");r=ser("BTC");q=pd.qcut(w,4,labels=False);print("BTC by premium quartile (low->high): net",r.groupby(q).mean().round(3).to_dict(),"gross",G.groupby(q).mean().round(3).to_dict(),"prem/X",w.groupby(q).mean().round(4).to_dict())
for v in ("비트코인 8시간 헤지","비용 낮음","비용 높음"): r=ser("BTC",v=v);print(v,"notional %/wk",f(r*ser("BTC",v=v,col="recv")*100))
k=ser("K200");print("K200 excluding vol0",f(k[~ser("K200",col="vol0")]))
for L in (0,3,8): print("NW lag",L,"BTC",round(nw(ser("BTC"),L),4),"K200",round(nw(k,L),4))
