"""Two Queries, eight answers each from the prompt before and after 079a81d, alternating. Run from backend/."""
import os,json,re,subprocess,threading,types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
os.environ["GOOGLE_API_KEY"]=os.environ["GOOGLE_EVAL"].strip(); os.environ.pop("GEMINI_FALLBACK_MODEL",None)
from legallens.core import llm as M
from legallens.core.gemini import Gemini
from legallens.core.embeddings import VoyageEmbedder
from legallens.evaluation.answer import RateLimiter
from legallens.law.corpus import Corpus
from legallens.ask.retrieval import retrieve
def prompt_at(rev):
    src=subprocess.check_output(["git","show",rev+":backend/src/legallens/core/llm.py"],text=True)
    return re.search(r'^_PROMPT = """(.*?)"""',src,re.S|re.M)[1]
OLD,NEW=prompt_at("079a81d^"),prompt_at("079a81d")
assert OLD!=NEW and "first state what the law" in NEW and "first state what the law" not in OLD
L=threading.Lock(); lim=RateLimiter(14)
def pace():
    with L: lim.wait()
class Two(M.GeminiLLM):
    def generate_with(s,prompt,q,ps,lang):
        return s._write_answer(M._LawOut,prompt.format(provisions=s._format(ps),web="",earlier="",query=q,language_name=M.LANGUAGE_NAMES[lang]))
llm=Two(Gemini(pace=pace)); G={c["id"]:c["query"] for c in json.load(open("evaluation/golden_set.json"))}
c=Corpus(Path("data/chroma").resolve(),VoyageEmbedder())
Q=[("rem-fir","en"),("rem-electricity-hi","hi")]; P={i:retrieve(G[i],c) for i,_ in Q}
print({i:[(p.act[:30],p.number) for p in ps][:4] for i,ps in P.items()})
D=Path(__file__).resolve().parent/"prompt-comparison"
def go(j):
    n,i,lang,v=j; f=D/f"{i}__{v}__{n}.json"
    if f.exists(): return
    try: g=llm.generate_with(OLD if v=="old" else NEW,G[i],P[i],lang)
    except Exception as e: print("FAIL",f.name,type(e).__name__,str(e)[:120]); return
    f.write_text(json.dumps(g.model_dump(mode="json"),ensure_ascii=False,indent=1))
with ThreadPoolExecutor(4) as t: list(t.map(go,[(n,i,l,v) for n in range(8) for i,l in Q for v in("old","new")]))
for i,_ in Q:
    for v in("old","new"):
        fs=sorted(D.glob(f"{i}__{v}__*.json")); print("\n=====",i,v,len(fs))
        for f in fs:
            d=json.loads(f.read_text()); s=json.dumps(d,ensure_ascii=False)
            print(f.stem[-1],"cites173" if '"173"' in s else "-", "SP" if "Superintendent" in s else "-","Magistrate" if "Magistrate" in s else "-", "| template-warning" if re.search("टेम्प|टैम्प|टेंप|टेम्|बाध्यकारी|मॉडल (कानून|अधिनियम)|template|binding",s) else "| no-warning", "|"," ".join(p["text"] for p in d["points"])[:330])
