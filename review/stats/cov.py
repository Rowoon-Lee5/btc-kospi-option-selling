"""Coverage/power of the studentized stationary bootstrap; DGP = stationary bootstrap (mean block 4 or 13) of demeaned actual data."""
from r1 import *
r=np.random.default_rng(11);NS=2000;NB=999
b=ser("BTC");k=ser("K200");d=(b-k).dropna();b0=ser("BTC",v="비용 0")
for n,x in (("BTC",b),("K200",k),("diff",d),("BTC0",b0)):
    x=np.asarray(x);x=x-x.mean();x=x;n0=len(x)
    for GB in (4,13):
        c=dict(t=0,pc=0,nw=0,sym=0);lo=hi=0;pw={.05:0,.08:0,.1:0,.15:0}
        for s in range(NS):
            y=x[idx(n0,GB,1,r)[0]];Y=y[idx(n0,4,NB,r)];m=y.mean();se=nw(y);mm=Y.mean(1);t=(mm-m)/nwm(Y);q=np.quantile(t,[.025,.975]);L,H=m-q[1]*se,m-q[0]*se;cs=np.quantile(abs(t),.95)
            c["t"]+=L<=0<=H;lo+=L>0;hi+=H<0;a,z=np.quantile(mm,[.025,.975]);c["pc"]+=a<=0<=z;c["nw"]+=abs(m/se)<1.96;c["sym"]+=abs(m/se)<=cs
            for e in pw: pw[e]+=(L+e>0)and(abs(m+e)/se>cs)
        print(n,"gen block",GB,{a:round(v/NS*100,1) for a,v in c.items()},"| truth below CI %.1f%% above CI %.1f%%"%(lo/NS*100,hi/NS*100),"| power",{e:round(v/NS*100) for e,v in pw.items()},flush=True)
