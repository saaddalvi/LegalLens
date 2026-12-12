# 02: Shared route context in the app factory

**What to build:** a prefactor with no visible change. Every route is currently a closure inside the app factory, sharing a set of helpers: current user, rate limit, database-required and UUID checks, daily-cap reserve and give-back, and the lazily built Corpus, LLM, Fallback, answerers and intake. Gather these into one small context object that the factory builds once. Routes are added through routers built from that context instead of being defined directly on the app, so a later ticket can move each feature's router out without touching the helpers. Routes stay in the app module for now. Health, readiness and the Clerk webhook stay on the app. See `../spec.md`.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [x] The app factory keeps its name and every argument, and the server entry point is unchanged.
- [x] One context object carries everything the browse, ask and contracts routes share. No route reaches back into factory locals except through it.
- [x] Browse, ask and contracts routes are registered through routers built from the context. Each router can be built from the context alone.
- [x] Every route keeps its path, method, response model, status codes, dependencies and streaming frames.
- [x] The lazy-build and warm-start behaviour is unchanged: nothing is built at import or factory time that wasn't before.
- [x] The full suite passes, with no change to what any existing test asserts.
