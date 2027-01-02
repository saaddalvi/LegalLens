# The model calls of one answer overlap

Answering makes three model calls for a first Query (scope check, Grader, generation) and a fourth for a Follow-up's rewrite, and they ran one after another. Timed on 2027-01-02 on Gemini's free tier, the wait for a call did not follow its size: a scope check that returns 13 tokens took between 0.5 and 8 seconds, and a Grader call with 16,000 tokens in could be quicker than one with 6,000. Searching the store takes about 5 ms and the embedding request about 300 ms. So the time went on waiting for the service, three or four times in a row, and shorter prompts or fewer Provisions would have risked the answers for little.

Each call now starts as soon as what it needs is known. The scope check, the Follow-up's rewrite and retrieval start together, and the Grader and an answer from the Provisions start together when retrieval is done. The prompts, the thresholds and the order of the Stages are unchanged, and the results are read in that order, so a refusal, a Verdict and a blocked answer come out as before. `tests/ask/test_overlap.py` compares the two ways on every path.

Over 14 timed answers to 9 different Queries the median went from 17.2 to 7.6 seconds (mean 15.3 to 8.7). Six were answered with overlap, and compared with the sum of their own calls; eight were answered in turn, and the overlapped time worked out from their calls. It was a small sample on a development machine, not the live service. The two that needed the web gained only 0.5 and 1.4 seconds: an answer that uses web sources cannot be started until they are in.

The costs:

- **Calls whose result is not used.** A refusal can spend two extra Gemini calls (three for a Follow-up), and an answer that uses web sources one. An answer from the Corpus alone, the usual case, costs none. `OVERLAP_CALLS=0` goes back to one call at a time, and the evaluation always works that way, as it needs nearly all of the free tier's 500 requests a day.
- **An Out-of-scope query now reaches Voyage.** It used to go to Gemini alone. Without a payment method Voyage allows 3 requests a minute, so a few refused Queries can make the next one wait 10 seconds or more. Nothing goes to the web search before the Verdict, as before.
- **`stages_ms` in the request log is time spent waiting in a Stage**, not how long its call took. A call that finished during an earlier Stage shows as almost nothing.

Streaming the answer as it is written was not done: it would show Points before the Citation check.
