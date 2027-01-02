import pickle
from pathlib import Path
from collections import defaultdict
from legallens.evaluation import answer as A, retrieval as R, followup as F
H=Path(__file__).resolve().parent/"cases"
L=lambda p:[pickle.loads(x.read_bytes()) for x in sorted(H.glob(p+"__*.pkl"))]
c={o.case_id:o for o in L("crag")}; p={o.case_id:o for o in L("plain")}
print("plain wrong, app right",[i for i in c if c[i].accurate and not p[i].accurate]); print("app wrong, plain right",[i for i in c if p[i].accurate and not c[i].accurate]); print("both wrong",[i for i in c if not p[i].accurate and not c[i].accurate])
old="""R""" 
new=set("en-hma-divorce en-dpa-penalty en-sma-notice hi-mw19-talaq rem-dv rem-parent-maintenance rem-divorced-maintenance".split())
for n,d in(("app",c),("plain",p)): print(n,"new",sum(d[i].accurate for i in new),len(new))
print("trust",[ (m,i,o.trust_label) for m,d in(("app",c),("plain",p)) for i,o in d.items() if o.trust_label not in("corpus","-","none")])
by=defaultdict(list)
rr=[o for r,g in L("retrieval") for o in r]
for o in rr: by[o.category].append(o)
for k,v in by.items(): print(k,len(v),R._metrics(v))
fk=defaultdict(list)
for o in L("followup"): fk[o.kind].append(o)
for k,v in fk.items(): print(k,F._metrics(v))
