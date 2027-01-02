import pickle,sys,json
from pathlib import Path
from legallens.evaluation import answer as A
H=Path(__file__).resolve().parent/"cases"
G={c.id:c for c in A.load_golden_set(Path("evaluation/golden_set.json"))}
for i in ["en-bsa-electronic","en-mta-deposit","rem-wages","poor-gst","en-hma-divorce","en-dpa-penalty","en-sma-notice","hi-mw19-talaq","rem-dv","rem-parent-maintenance"]:
    o=pickle.loads((H/f"crag__{i}.pkl").read_bytes())
    print("\n###",i,"ACCURATE",o.accurate,"| Q:",o.query,"\nREF:",G[i].reference,"\nANS:",o.response.answer)
    for p in o.response.points: print("  *",p.model_dump())
    print("UNSUPPORTED:",[c.model_dump() for c in o.claims or [] if A._is_unsupported(c)])
