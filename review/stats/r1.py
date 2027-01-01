import json, math, pickle
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import norm, skew, kurtosis
pd.set_option("display.width",220); pd.set_option("display.max_columns",40)
P=Path(__file__).resolve().parents[2]; O=P/"data/processed"
T=pd.read_parquet(O/"pnl_v1.parquet"); C=json.loads((P/"docs/costs_v1.json").read_text(encoding="utf-8"))
S=pd.read_csv(O/"summary_v1.csv")
def ser(mk,a="2020",b="2025-12-26",v="기본",col="ret",kind="매주"):
    q=T[(T["var"]==v)&(T.kind==kind)&(T.mk==mk)&(T.key>=a)&(T.key<=b)].sort_values("key"); return q.set_index("key")[col]
def nw(x,L=3):
    x=np.asarray(x,float);n=len(x);e=x-x.mean();s=(e@e)
    for k in range(1,L+1): s+=2*(1-k/(L+1))*(e[k:]@e[:-k])
    return math.sqrt(max(s,1e-12))/n
def idx(n,B,nb,r):
    out=np.empty((nb,n),int);cur=r.integers(n,size=nb)
    for j in range(n):
        if j: cur=np.where(r.random(nb)<1/B,r.integers(n,size=nb),(cur+1)%n)
        out[:,j]=cur
    return out
def nwm(X,L=3):
    n=X.shape[1];E=X-X.mean(1,keepdims=True);s=(E*E).sum(1)
    for k in range(1,L+1): s=s+2*(1-k/(L+1))*(E[:,k:]*E[:,:-k]).sum(1)
    return np.sqrt(np.maximum(s,1e-12))/n
def ci(x,B=4,nb=10000,seed=7,L=3):
    x=np.asarray(x,float);r=np.random.default_rng(seed);X=x[idx(len(x),B,nb,r)];m=x.mean();s=nw(x,L);t=(X.mean(1)-m)/nwm(X,L)
    q=np.quantile(t,[.025,.975]);pc=np.quantile(X.mean(1),[.025,.975])
    psym=(1+(abs(t)>=abs(m/s)).sum())/(nb+1); a=(t>=m/s).mean();b=(t<=m/s).mean();peq=min(1,2*min(a,b)); cs=np.quantile(abs(t),.95)
    return dict(m=m,sd=x.std(ddof=1),nw=s,t=m/s,pN=2*norm.sf(abs(m/s)),lo=m-q[1]*s,hi=m-q[0]*s,psym=psym,peq=peq,symlo=m-cs*s,symhi=m+cs*s,pclo=pc[0],pchi=pc[1],hi1=m-np.quantile(t,.05)*s)
def main():
    b=ser("BTC");k=ser("K200");d=(b-k).dropna()
    print("== 1 main"); R=pd.DataFrame({n:ci(x) for n,x in (("BTC",b),("K200",k),("diff",d))}).T; print(R.round(4).to_string())
    p=R.psym.values;o=np.argsort(p);h=np.empty(3);c=0
    for i,j in enumerate(o): c=max(c,(3-i)*p[j]);h[j]=min(1,c)
    print("holm",h)
    print("== 9 zero cost")
    print(pd.DataFrame({"BTC0":ci(ser("BTC",v="비용 0")),"BTC0_B13":ci(ser("BTC",v="비용 0"),13),"BTC0_seed2":ci(ser("BTC",v="비용 0"),seed=99),"K200 monthly82":ci(ser("K200","2020-03","2026-12",kind="매월"),3)}).T.round(4).to_string())
    Z=S.assign(a=(S.lo>0)|(S.hi<0),b=S.p<.05,c=(S.lo13>0)|(S.hi13<0)); print(Z[Z.a|Z.b|Z.c][["var","kind","sample","what","n","mean","lo","hi","p","lo13","hi13"]].round(4).to_string())
    print("== 5 stats")
    for n,x in (("BTC",b),("K200",k),("diff",d),("K200 2026",ser("K200","2026","2027")),("BTC 2026",ser("BTC","2026","2027"))):
        a=np.asarray(x);e=a-a.mean();ac=[(e[j:]*e[:-j]).sum()/(e*e).sum() for j in range(1,14)];q=np.sort(a);c5=int(.05*len(a))
        print(n,len(a),"skew %.2f exkurt %.2f"%(skew(a),kurtosis(a)),"ac",np.round(ac[:6],3),"LB13 %.1f"%(len(a)*(len(a)+2)*sum(r*r/(len(a)-j-1) for j,r in enumerate(ac))),"med %.4f trim5 %.4f dropbest1 %.4f dropworst5 %.4f dropbest5 %.4f"%(np.median(a),q[c5:len(a)-c5].mean(),q[:-1].mean(),q[5:].mean(),q[:-5].mean()))
    print("corr",np.corrcoef(b.reindex(d.index),k.reindex(d.index))[0,1],"BTC mean on 300",b.reindex(d.index).mean())
    print("worst",b.idxmin(),b.min(),k.idxmin(),k.min(),d.idxmin())
    print("== incl 2026")
    b6=ser("BTC","2020","2027");k6=ser("K200","2020","2027");d6=(b6-k6).dropna()
    R=pd.DataFrame({n:{**ci(x),"n":len(x)} for n,x in (("BTC",b6),("K200",k6),("diff",d6),("K200_2026",ser("K200","2026","2027")),("diff_2026",d6[d6.index>="2026"]))}).T;print(R.round(4).to_string())
    q=T[(T["var"]=="기본")&(T.kind=="매주")&(T.mk=="K200")&(T.key>="2026")];print(q.assign(m=q.key.str[:7]).groupby("m").agg(n=("ret","size"),mean=("ret","mean"),mn=("ret","min"),v0=("vol0","sum")).round(3).T.to_string())
    for lab,g in q.groupby("vol0"): print("2026 vol0",lab,len(g),{a:round(v,3) for a,v in ci(g.ret).items() if a in("m","lo","hi","psym")})
    kv=T[(T["var"]=="기본")&(T.kind=="매주")];print(kv.groupby(["mk",kv.key.str[:4]]).agg(n=("ret","size"),mean=("ret","mean"),v0=("vol0","sum")).round(3).to_string())
    print("== drop one year")
    for y in range(2020,2026):
        out=[]
        for x in (b,k,d): c=ci(x[~x.index.str.startswith(str(y))],nb=3000); out.append("%.4f[%.3f,%.3f]"%(c["m"],c["lo"],c["hi"]))
        print(y,out)
    print("== 3 MDE")
    for n,x in (("BTC",b),("K200",k),("diff",d)): s=nw(x);print(n,"NWse %.4f iid %.4f MDE80 %.4f HolmFirst %.4f"%(s,np.std(x,ddof=1)/len(x)**.5,2.8016*s,(norm.ppf(1-.05/6)+.8416)*s),"test vs 5%%: t=%.2f"%((np.mean(x)-.05)/s))
if __name__=="__main__": main()
