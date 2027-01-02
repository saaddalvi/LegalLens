"""Renders the saved cases with the project's own report code into report.md and follow_up_answers.json here."""
import json,pickle,sys
from datetime import date
from pathlib import Path
from collections import defaultdict
from legallens.evaluation import answer as A, retrieval as R, followup as F
from legallens.core.embeddings import VOYAGE_MODEL
D=Path(__file__).resolve().parent; H=D/"cases"
G=[c.id for c in A.load_golden_set(Path("evaluation/golden_set.json"))]
FC=F.load_followup_cases(Path("evaluation/follow_up_cases.json"))
L=lambda p,ids:[pickle.loads((H/f"{p}__{i}.pkl").read_bytes()) for i in ids]
def by(os,k):
    d=defaultdict(list)
    for o in os: d[getattr(o,k)].append(o)
    return d
def mode(m):
    os=L(m,G); return A.ModeResult(**A._metrics(os).model_dump(),by_category={c:A._metrics(x) for c,x in by(os,"category").items()},outcomes=os)
modes={m:mode(m) for m in("plain","crag")}
rs=L("retrieval",G); ro=[o for r,g in rs for o in r]; go=[o for r,g in rs for o in g]
g=R._grader_evaluation(go,not_graded=len(G)-len(go))
re=R.RetrievalEvaluation(overall=R._metrics(ro),by_category={c:R._metrics(x) for c,x in by(ro,"category").items()},outcomes=ro,not_measured=len(G)-len(ro),grader_evaluation=g)
fo=L("followup",[c.id for c in FC])
fe=F.FollowUpEvaluation(overall=F._metrics(fo),by_kind={k:F._metrics(x) for k,x in by(fo,"kind").items()},outcomes=fo,not_measured=sum(not o.recall_measured for o in fo))
run=dict(run_date=date(2027,1,1),embedding_model=VOYAGE_MODEL); M="gemini-3.5-flash-lite"
(D/"report.md").write_text("\n".join([A.render_report(A.EvaluationResult(modes=modes)),R.render_retrieval_report(re,**run),R.render_grader_report(g,**run,gemini_model=M,fallback_model=None),F.render_followup_report(fe,**run,gemini_model=M)]))
(D/"follow_up_answers.json").write_text(F.render_followup_answers(fe,**run,gemini_model=M))
if len(sys.argv)>1:
    old={c["id"] for c in json.load(open(sys.argv[1]))}&set(G); print("shared",len(old))
    for m,r in modes.items(): print(m,sum(o.accurate for o in r.outcomes if o.case_id in old),[o.case_id for o in r.outcomes if o.case_id in old and not o.accurate])
    for o in modes["plain"].outcomes:
        if o.case_id=="rem-fir" or o.hallucinated_before_block: print(o.case_id,o.hallucinated_before_block,o.accurate,o.response.answer[:400])
    for m,r in modes.items():
        for o in r.outcomes:
            for c in o.claims or []:
                if A._is_unsupported(c) and m=="crag": print("UNSUP",o.case_id,c.basis,c.claim[:130])
