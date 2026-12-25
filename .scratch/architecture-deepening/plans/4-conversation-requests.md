# Law Conversation Requests Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One module makes every Law conversation request, with one rule for a refused token.

**Architecture:** `lib/law-conversation-requests.ts` owns addresses, the token, status codes and the answer stream, and returns named outcomes. The screens decide only what to show for each. `Conversation` loses the eight props that never vary.

**Tech Stack:** TypeScript, React 19, Next 16, Clerk, Vitest.

**Spec:** `.scratch/architecture-deepening/spec.md`, change 4

## Global Constraints

- Every sentence a reader sees stays as it is.
- An answer shows when its `answer` event arrives, not when the stream closes.
- `conversation` is reported before `answer`, so the address changes first.
- A request is sent at most twice: the second time only after a 401, and only with a different token.
- Branch: `conversation-requests`, from `main` with change 3 merged.
- Checks, in `frontend/`: `npx vitest run`, `npx tsc --noEmit`, `npx eslint`, `npm run build`.

## Review Focus

1. A tab left open until its token is refused: asking works without pressing Try again (Task 2).
2. The session has really ended: one request, then "Sign in again", which comes back to the same conversation (Tasks 1 and 2).
3. The connection drops after the answer has arrived: the answer stays, with no error (Task 1).
4. The reader leaves while a fresh token is being fetched: nothing more is sent (Task 1).
5. Deleting a conversation that another tab already deleted counts as deleted (Task 1).

---

### Task 1: The requests module

**Files:**
- Create: `frontend/src/lib/law-conversation-requests.ts`, `frontend/src/lib/law-conversation-requests.test.ts`
- Modify: `frontend/src/lib/ask-types.ts`, `frontend/src/app/stage-list.tsx`, `frontend/src/app/chat/conversation.tsx` (the `Stage` type moves to `ask-types.ts`, so that `lib` does not import from `app`)

**Interfaces:**
- Consumes: `API_URL`, `readEvents`, `retryAfterSeconds`, `waitText`
- Produces:

```ts
export type GetToken = (options?: { skipCache?: boolean }) => Promise<string | null>;
export type Failure =
  | { kind: "session" }                           // 401, with no other token to try
  | { kind: "gone" }                              // 404 for a named conversation
  | { kind: "busy"; retryAfter: number | null }   // 429
  | { kind: "invalid" }                           // 422
  | { kind: "unavailable" }                       // 5xx, or an `error` event
  | { kind: "unreachable" }                       // no response, no body, or a stream cut short
  | { kind: "other" }                             // any other status
  | { kind: "aborted" };                          // the caller's signal; nothing to show
export type Result<T> = { ok: true; value: T } | { ok: false; failure: Failure };
export type AskHandlers = {
  conversationId?: string;
  signal: AbortSignal;
  onStage: (stage: Stage) => void;
  onSaved: (conversation: ConversationRef) => void;
  onAnswer: (response: AskResponse) => void;
};
export type LawConversationRequests = {
  list(signal: AbortSignal): Promise<Result<ConversationRef[]>>;
  load(id: string, signal: AbortSignal): Promise<Result<ConversationTurn[]>>;
  ask(query: string, handlers: AskHandlers): Promise<Failure | null>;
  remove(id: string): Promise<Failure | null>;      // null for a 404 too
};
export function lawConversationRequests(getToken: GetToken): LawConversationRequests;
export function failureMessage(failure: Exclude<Failure, { kind: "session" | "gone" | "aborted" }>): string;
```

`failureMessage` leaves out two outcomes that need words of their own: `session` has `sessionMessage`, and for `gone` `Conversation` keeps its two sentences (one when loading, a longer one when asking).

- [x] **Step 1: Write the tests** against a stubbed `fetch`. Helpers: `respond(status, body?, headers?)`, `stream(...frames)`, `sent()` (the `[method, path, Authorization]` of each request), and `tokens(first, fresh)`, a `getToken` that returns `fresh` for `skipCache`.

| Test | Asserts |
|---|---|
| `sends the token, and reads and deletes at the conversation's address` | `load("a b")` sends `["GET", "/ask/conversations/a%20b", "Bearer t"]`; `remove("a b")` the same with `DELETE` |
| `sends once more with a fresh token when the first is refused` | 401 then 200, `tokens("old", "new")`: result ok; Authorization values `["Bearer old", "Bearer new"]` |
| `does not send again without a different token` (`fresh` is `null`, then `"old"`) | one request; `{ kind: "session" }` |
| `gives up after a second refusal` | 401, 401: two requests; `{ kind: "session" }` |
| `names each failure` (`it.each`) | 404 → gone, 429 with `Retry-After: 90` → `{ kind: "busy", retryAfter: 90 }`, 422 → invalid, 500 and 503 → unavailable, 418 → other, rejected `fetch` → unreachable |
| `counts a conversation already gone as deleted` | `remove` on a 404 resolves to `null` |
| `reports Stages, then the conversation, then the answer` | the handlers' calls, in that order; resolves to `null` |
| `reports the answer before the stream closes` | with a stream held open after `answer`, `onAnswer` has been called |
| `keeps the answer when the connection drops after it` | the stream errors after `answer`: resolves to `null` |
| `fails when the stream ends without an answer` | `error` event → unavailable; stream closed early → unreachable |
| `calls a 404 "gone" only for a named conversation` | `ask` without `conversationId` on a 404 → other |
| `says nothing once aborted` | aborted mid-stream → `{ kind: "aborted" }`, no later handler call; aborted while the fresh token is awaited → no second request |

Also one `it.each` for `failureMessage`, with the exact sentences `errorMessage` in `ask-stream.ts` gives today for `null`, 429 (90 seconds, 30 seconds, none), 422, 503 and 418.

- [x] **Step 2:** Run the file. Expected: FAIL, module not found.
- [x] **Step 3: Implement.** One private `send(path, init, signal)` holds the token rule and the mapping of statuses. `failureMessage` takes over the sentences of `errorMessage`. The body of an ask is `{ query, conversation_id }`, as today.
- [x] **Step 4:** Run it again. Expected: PASS.
- [x] **Step 5:** Commit: `Make every Law conversation request in one module`

### Task 2: Use it, and drop the fixed props

**Files:**
- Move: `frontend/src/app/chat/conversation.tsx` → `frontend/src/app/ask/conversation.tsx` (`git mv`)
- Modify: `app/ask/ask-view.tsx`, `app/ask/law-conversations.ts`, `app/chat/confirm-delete.tsx`, `app/chat/conversation-list.tsx`, `lib/ask-stream.ts` (all under `frontend/src/`)
- Test: `app/ask/ask-view.test.tsx`, `app/ask/conversations.test.tsx`
- Docs: `docs/guides/API_ROUTES.md:365-370`, `docs/guides/FRONTEND.md` (section 6, the file tree)

**Interfaces:**
- Consumes: Task 1
- Produces:

```ts
// ask/law-conversations.ts
export function useLawConversationRequests(): LawConversationRequests; // stable while getToken is
// Conversation's props
{ conversationId?, initialQuery?, focusBoxOnArrival?, onSaved, onMissing, onGone, onStartNew }
// ConfirmDelete: `path` is replaced by
remove: () => Promise<Failure | null>;
// ConversationList: `apiPathOf` is replaced by
onDelete: (conversationId: string) => Promise<Failure | null>;
```

- [ ] **Step 1: Write the failing test** in `ask-view.test.tsx`:

```ts
it("asks again by itself with a fresh token when the first is refused", async () => {
  getToken.mockImplementation(async (o?: { skipCache?: boolean }) => (o?.skipCache ? "fresh" : "stale"));
  const fn = vi.fn(async (_url: string, init?: RequestInit) =>
    (init?.headers as Record<string, string>).Authorization === "Bearer fresh"
      ? sseResponse([done()])
      : { ok: false, status: 401 },
  );
  stubFetch(fn);
  await ask();
  expect(await screen.findByText(base.answer)).toBeInTheDocument();
  expect(fn).toHaveBeenCalledTimes(2);
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});
```

- [ ] **Step 2:** Run it. Expected: FAIL, with the "could not confirm your sign-in" alert.
- [ ] **Step 3: Implement.**
  - `useLawConversationRequests` memoises on `getToken`: the effects that load depend on it.
  - `Conversation` keeps its state, focus and scrolling. The values of the eight props move into it from `ask-view.tsx`: `MAX_QUERY`, the two sentences, the empty screen and `signInReturnTo`. The two addresses go, as the requests module has them.
  - `ConfirmDelete` drops its own `skipCache` handling and keeps its three sentences: `session`, `unreachable`, and one for everything else.
  - `errorMessage` goes from `ask-stream.ts`; `detectedLang` stays.
- [ ] **Step 4:** Run `grep -rnE "API_URL|Bearer|skipCache|res\.status" src/app`. Expected: nothing outside tests.
- [ ] **Step 5:** Run the four checks. Expected: all pass. In the two existing screen test files, only import paths may change: their fake `getToken` gives the same token each time, so nothing is sent twice.
- [ ] **Step 6: Look at it.** Run the app: ask, follow up, reload the conversation, delete it.
- [ ] **Step 7: Docs.** The three rows of `API_ROUTES.md` become one, for `lib/law-conversation-requests.ts`. In `FRONTEND.md`, the error table is keyed by outcome, and the 401 rows say that a fresh token is tried first.
- [ ] **Step 8:** Commit: `Ask, load, list and delete through one module`
