import pickle
from pathlib import Path
from collections import defaultdict
from legallens.evaluation import answer as A, followup as F
H=Path(__file__).resolve().parent/"cases"
for i in ("fu-deposit-time","fu-wages-remedy"):
    print(pickle.loads((H/f"followup__{i}.pkl").read_bytes()).model_dump_json(indent=1)[:5000])
new=set("en-hma-divorce en-dpa-penalty en-sma-notice hi-mw19-talaq rem-dv rem-parent-maintenance".split())
os=[pickle.loads(p.read_bytes()) for p in H.glob("crag__*.pkl")]
for n,x in (("new",[o for o in os if o.case_id in new]),("old",[o for o in os if o.case_id not in new])):
    m=A._metrics(x); print(n,len(x),sum(o.accurate for o in x),m.marker_support_rate,m.answers_with_unsupported_claim_rate)
fam=("Marriage","Dowry","Domestic","Parents","Shariat","Divorce")
print("family cited in old cases:",[(o.case_id,c.act,c.number) for o in os if o.case_id not in new for c in o.response.citations if any(f in c.act for f in fam)])
import re
ids=[c.id for c in A.load_golden_set(Path("evaluation/golden_set.json"))]
print("not accurate:",[o.case_id for o in os if not o.accurate])
for o in [pickle.loads(p.read_bytes()) for p in H.glob("retrieval__*.pkl")]:
    for g in o[1]:
        if (g.label=="answerable" and g.verdict!="correct") or (g.label!="answerable" and g.verdict!="incorrect"): print("grader",g)
