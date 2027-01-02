"""Resumable full evaluation. Run from backend/: python ../.scratch/family-acts-evaluation/run.py [--limit N]
Each finished case is saved in cases/; a rerun does only what is missing. Uses GOOGLE_EVAL, one
model throughout (no backup model), 14 Gemini requests and 3 Voyage requests a minute."""
import argparse, logging, os, pickle, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ["GOOGLE_API_KEY"] = os.environ["GOOGLE_EVAL"].strip()
os.environ.pop("GEMINI_FALLBACK_MODEL", None)
from legallens.ask.answering import Answerer
from legallens.ask.fallback import default_fallback
from legallens.core.embeddings import VoyageEmbedder
from legallens.core.gemini import Gemini
from legallens.core.llm import GeminiLLM
from legallens.evaluation.answer import GeminiJudge, RateLimiter, judging_gemini, load_golden_set, run_evaluation
from legallens.evaluation.followup import load_followup_cases, run_followup_evaluation
from legallens.evaluation.retrieval import run_retrieval_evaluation
from legallens.law.corpus import Corpus

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int)
ap.add_argument("--category"); ap.add_argument("--part", action="append"); ap.add_argument("--out", type=Path, default=HERE)
ap.add_argument("--backend", type=Path, default=Path(".")); args = ap.parse_args()
OUT, B = args.out, args.backend; (OUT / "cases").mkdir(parents=True, exist_ok=True)
stop = threading.Event()
calls = {"gemini": 0, "voyage": 0}

class Watch(logging.Handler):
    def emit(self, r):
        if r.exc_info and "PerDay" in str(r.exc_info[1]): stop.set()
logging.basicConfig(filename=OUT / "run.log", level=logging.WARNING, format="%(asctime)s %(name)s %(message)s")
logging.getLogger().addHandler(Watch())

class Paced:
    def __init__(s, n, name): s.l, s.r, s.n = threading.Lock(), RateLimiter(n), name
    def wait(s):
        with s.l: s.r.wait(); calls[s.n] += 1
gem, voy = Paced(14, "gemini"), Paced(3, "voyage")

class Cached:
    """The app's embedder, with each Query's vector kept: the same Query is searched in several parts."""
    def __init__(s): s.v, s.c, s.l = VoyageEmbedder(), {}, threading.Lock()
    def embed(s, texts, *, is_query):
        assert is_query
        with s.l:
            new = [t for t in dict.fromkeys(texts) if t not in s.c]
            if new:
                voy.wait(); s.c.update(zip(new, s.v.embed(new, is_query=True)))
            return [s.c[t] for t in texts]

emb = Cached()
store = (B / "data/chroma").resolve()
corpus = Corpus(store, emb)
assert corpus.count() == 3895, corpus.count()
golden = [c for c in load_golden_set(B / "evaluation/golden_set.json") if args.category in (None, c.category)]
follow = load_followup_cases(B / "evaluation/follow_up_cases.json")
emb.embed([c.query for c in golden] + [c.follow_up for c in follow], is_query=True)
llm = GeminiLLM(Gemini(pace=gem.wait))
judge = GeminiJudge(judging_gemini(gem.wait)); fjudge = GeminiJudge(judging_gemini(gem.wait), show_citations=True)
web = default_fallback()

def ask(mode):
    import legallens.evaluation.answer as A
    def go(case):
        from functools import partial
        ans = Answerer(corpus=corpus, llm=llm, fallback=web, crag=mode == "crag")
        o = A._evaluate_case(case, A._with_retries(partial(ans.answer, case.query, endpoint="evaluation")),
                             corpus=corpus, judge=judge, faithfulness_judge=judge)
        if o.judging_failed: raise RuntimeError("faithfulness judging failed")
        return o
    return go
def retr(case):
    r = run_retrieval_evaluation([case], corpus=corpus, grader=llm)
    g = r.grader_evaluation.outcomes if r.grader_evaluation else []
    for o in [*r.outcomes, *g]:
        if o.error: raise RuntimeError(o.error)
    return r.outcomes, g
def foll(case):
    o = run_followup_evaluation([case], corpus=corpus, judge=fjudge,
        answerer=Answerer(corpus=corpus, llm=llm, fallback=web)).outcomes[0]
    if o.error or o.answer_error: raise RuntimeError(o.error or o.answer_error)
    return o

fails = [0]
def one(part, fn, case):
    f = OUT / "cases" / f"{part}__{case.id}.pkl"
    if f.exists() or stop.is_set(): return
    t = time.time()
    try: o = fn(case)
    except Exception as e:
        logging.getLogger("run").warning("%s %s failed", part, case.id, exc_info=True)
        fails[0] += 1
        if fails[0] >= 6: stop.set()
        print("FAIL", part, case.id, type(e).__name__, str(e)[:150], flush=True); return
    fails[0] = 0
    tmp = f.with_suffix(".tmp"); tmp.write_bytes(pickle.dumps(o)); tmp.rename(f)
    print("ok", part, case.id, f"{time.time()-t:.0f}s", calls, flush=True)

for part, fn, cases in (("crag", ask("crag"), golden), ("retrieval", retr, golden), ("followup", foll, follow), ("plain", ask("plain"), golden)):
    if args.part and part not in args.part: continue
    with ThreadPoolExecutor(4) as t: list(t.map(lambda c: one(part, fn, c), cases[:args.limit]))
    n = len(list((OUT / "cases").glob(part + "__*.pkl")))
    print(f"== {part}: {n}/{len(cases)} saved", flush=True)
import legallens; print("== code", legallens.__file__, "store", store)
print("STOPPED EARLY" if stop.is_set() else "FINISHED", calls)
