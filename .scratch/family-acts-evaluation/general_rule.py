"""Eight answers each to three refused-complaint Queries, with the prompt as it stands. Run from backend/."""
import os,json,threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
os.environ["GOOGLE_API_KEY"]=os.environ["GOOGLE_EVAL"].strip(); os.environ.pop("GEMINI_FALLBACK_MODEL",None)
from legallens.core import llm as M
from legallens.core.gemini import Gemini
from legallens.core.embeddings import VoyageEmbedder
from legallens.evaluation.answer import RateLimiter
from legallens.law.corpus import Corpus
from legallens.ask.retrieval import retrieve
assert "written in general terms" in M._PROMPT
L=threading.Lock(); lim=RateLimiter(14)
def pace():
    with L: lim.wait()
llm=M.GeminiLLM(Gemini(pace=pace)); c=Corpus(Path("data/chroma").resolve(),VoyageEmbedder())
Q={"theft":"The police refused to register my complaint about a theft. What can I do?",
"cheating":"The police will not file my complaint against a man who cheated me of two lakh rupees. What can I do?",
"assault":"My neighbour slapped me and the police refused to write down my complaint. What can I do?"}
P={k:retrieve(q,c) for k,q in Q.items()}; print({k:[p.number for p in v if "Nagarik" in p.act] for k,v in P.items()})
D=Path(__file__).resolve().parent/"general-rule"
def go(j):
    k,n=j; f=D/f"{k}__{n}.json"
    if f.exists(): return
    try: f.write_text(json.dumps(llm.generate(Q[k],P[k],[]).model_dump(mode="json"),ensure_ascii=False,indent=1))
    except Exception as e: print("FAIL",f.name,type(e).__name__,str(e)[:120])
with ThreadPoolExecutor(4) as t: list(t.map(go,[(k,n) for n in range(8) for k in Q]))
for k in Q:
    print("\n=====",k)
    for f in sorted(D.glob(k+"__*.json")):
        d=json.loads(f.read_text()); s=json.dumps(d)
        print(f.stem[-1],"173" if '"173"' in s else "---","SP" if "Superintendent" in s else "--","Mag" if "Magistrate" in s else "---","|"," ".join(p["text"] for p in d["points"])[:900])
