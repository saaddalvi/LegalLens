"""The remedies answers before and after the prompt change 079a81d. Run with PYTHONPATH=backend/src."""
import pickle, json
from pathlib import Path
from legallens.evaluation import answer as A
H=Path(__file__).resolve().parent
G={c["id"]:c for c in json.load(open("backend/evaluation/golden_set.json"))}
a=[];b=[]
for f in sorted((H/"remedies-after-prompt/cases").glob("*.pkl")):
    n=pickle.loads(f.read_bytes()); o=pickle.loads((H/"cases"/f.name).read_bytes()); a.append(o); b.append(n)
    print("\n#####",n.case_id,"before",o.accurate,"after",n.accurate,"| hit",o.retrieval_hit,n.retrieval_hit,"| words",len(o.response.answer.split()),len(n.response.answer.split()),n.trust_label,"\nQ:",n.query,"\nREF:",G[n.case_id]["reference"],"\nAFTER:",n.response.answer,"\nCITED:",[(c.act,c.number) for c in n.response.citations])
for k,x in (("before",a),("after",b)): print(k,sum(o.accurate for o in x),len(x),A._metrics(x).model_dump(exclude_none=True))
