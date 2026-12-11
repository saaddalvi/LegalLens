# 03: Follow-ups on Ask are understood

**What to build:** in a Law conversation, a user asks "what about for a minor?" and gets an answer about the thing they meant, with Citations to the right Provisions. The user sees their own words, plus an "Understanding your follow-up" Stage. See `../spec.md`, Answering decisions.

**Blocked by:** 02

**Status:** ready-for-agent

- [x] The scope check sees the history: a short Follow-up is not refused as off topic, and "so should I sue them?" is refused as personal advice.
- [x] A Follow-up is rewritten into a standalone Query in its own language, which drives retrieval (including a named Provision), the Grader and the web Fallback.
- [x] The user's own wording is what is saved, shown and passed to generation, alongside the history.
- [x] A first Query is classified and answered exactly as before, with no rewrite.
- [x] If the rewrite fails, the original Query is used and the user still gets an answer.
- [x] Only the last 10 turns of the open conversation are used, and nothing from any other.
- [x] A Follow-up neither reads nor writes the answer cache. A first Query still does, and a cache hit is saved as a new conversation.
- [x] Prompts treat earlier turns and the Query as untrusted data.
- [x] Contract conversations behave as before: their web search still never sees the rewrite (ADR 0006).
- [x] The guides describing how a Query is answered are updated.
