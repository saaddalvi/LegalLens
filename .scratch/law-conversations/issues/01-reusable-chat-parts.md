# 01: Make the Contract chat's parts reusable

**What to build:** a prefactor with no visible change. The parts of the Contract chat that Law conversations will also need (the message list with its Query bubbles, Stages and folded sources, the question box at the foot, and the sidebar of conversations with its drawer and delete confirmation) can be used by a screen that has no Contract. The Contract page uses them and behaves exactly as before. See `../spec.md`.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] The shared parts take no Contract-specific data they don't need: Clause references, the Contract brief, starter questions and tabs stay with the Contract page.
- [ ] The Contract page looks and behaves as before, at desktop and phone width.
- [ ] The existing Contract screen tests pass without changes to what they assert.
