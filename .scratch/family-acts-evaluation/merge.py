"""Prints the results of the cases saved by run.py. Run from backend/ with PYTHONPATH=src."""
import pickle
from pathlib import Path
from collections import defaultdict
from legallens.evaluation import answer as A, retrieval as R, followup as F
H=Path(__file__).resolve().parent/"cases"
def load(part,ids): return [pickle.loads(p.read_bytes()) for i in ids if (p:=H/f"{part}__{i}.pkl").exists()]
G=A.load_golden_set(Path("evaluation/golden_set.json")); ids=[c.id for c in G]
for mode in ("crag","plain"):
    os=load(mode,ids); by=defaultdict(list)
    for o in os: by[o.category].append(o)
    print("\n#",mode,A._metrics(os).model_dump(exclude_none=True))
    for c,x in by.items(): print("  ",c,sum(o.accurate for o in x),"/",len(x),"hit",sum(bool(o.retrieval_hit) for o in x),"/",sum(o.retrieval_hit is not None for o in x))
    for o in os:
        if not o.accurate or o.retrieval_hit is False or o.blocked: print("   -",o.case_id,"accurate",o.accurate,"hit",o.retrieval_hit,o.response_type,o.trust_label,"blocked",o.blocked,[(c.act,c.number) for c in o.response.citations])
rs=load("retrieval",ids); out=[o for r,g in rs for o in r]; gr=[o for r,g in rs for o in g]
print("\n# retrieval",len(out),R._metrics(out)); print("missed",[(o.case_id,[e.provision.number for e in o.expected if e.rank is None]) for o in out if any(e.rank is None for e in o.expected)])
print("# grader",len(gr)); [print("  ",o) for o in gr[:1]]
ge=R._grader_evaluation(gr,not_graded=len(G)-len(gr)); print({k:v for k,v in ge.model_dump().items() if k!="outcomes"})
fs=load("followup",[c.id for c in F.load_followup_cases(Path("evaluation/follow_up_cases.json"))]); print("\n# followup",len(fs),F._metrics(fs))
for o in fs:
    if o.accurate is False: print("   - wrong",o.case_id)
