# LegalLens: the frontend

How the web app in `frontend/` works: its routes and components, how it calls the backend and reads streamed answers, how sign-in works in the browser, what it keeps on the client, and how it is tested. Terms such as Query, Provision, Citation, Clause, Clause reference, Contract conversation, Follow-up, Stage and Trust label are defined in [GLOSSARY.md](../../GLOSSARY.md).

This file does not repeat the visual design or the product rules: see [DESIGN.md](../../DESIGN.md) and [PRODUCT.md](../../PRODUCT.md). For the backend routes see [API_ROUTES.md](API_ROUTES.md), for the answering loop [pipeline.md](pipeline.md), for the Contract feature on the server [CONTRACTS.md](CONTRACTS.md), and for token checks, the database and limits [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md).

Paths below are relative to `frontend/src/` unless they say otherwise.

---

## 1. At a glance

```mermaid
flowchart LR
    subgraph Browser
        UI[React screens<br/>/ , /ask , /contracts]
        CK[Clerk SDK<br/>session token]
        SS[(sessionStorage<br/>answered /ask Queries)]
        UI --- CK
        UI --- SS
    end
    subgraph Next[Next.js server]
        PX[proxy.ts<br/>signed in?]
        LAW[/law pages<br/>cached reads/]
    end
    API[FastAPI backend]
    Browser -- page requests --> PX
    PX --> LAW
    UI -- "fetch + Bearer token<br/>JSON and SSE" --> API
    LAW -- "fetch, no token" --> API
```

Two things shape the whole app:

1. **The browser calls the backend directly.** There are no Next.js API routes or Server Actions. `/ask` and the Contract screens `fetch` the FastAPI service from the browser, so the backend must allow the site's origin through CORS.
2. **Only the law browser reads data on the Next.js server.** The pages under `/law` are Server Components that read the Corpus through the backend and cache the result.

### Stack

| Piece | Version (`frontend/package.json`) | Used for |
|---|---|---|
| Next.js, App Router | 16.4.6 | Routing, rendering, caching |
| React | 19.3.0 | UI |
| `@clerk/nextjs` | ^7.10.8 | Sign-in, session tokens |
| Tailwind CSS | 4.3.3, through `@tailwindcss/turbopack` | Styling. There is no PostCSS config: `next.config.ts` runs Tailwind as a Turbopack loader on `*.css` |
| `next/font/google` | | Anek Latin, Anek Devanagari, Tiro Devanagari Hindi |
| TypeScript | ^5, `strict` | Types; `@/` maps to `src/` |
| Vitest, Testing Library, jsdom | ^3.2, ^16.3, ^31 | Component and unit tests |
| ESLint | ^9 with `eslint-config-next` | Linting |

There is no state-management, data-fetching or Markdown library. Server data lives in component state, and answer text is rendered as plain text.

---

## 2. Next.js behaviour this app relies on

This Next.js version differs from older ones (`frontend/AGENTS.md` says to read the docs bundled in `frontend/node_modules/next/dist/docs/` before writing code). `next.config.ts` turns on two features:

```ts
cacheComponents: true,
partialPrefetching: true,
```

What follows from them, and from Next 16:

| Behaviour | Where you see it |
|---|---|
| **Cache Components.** Data is fetched per request unless a function opts in with `"use cache"`. Next prerenders a static shell and streams the rest into `<Suspense>` boundaries. | `lib/law-api.ts`, the `/law` pages |
| **Route params and search params are only known per request,** so they are read inside `<Suspense>`. | `app/ask/page.tsx`, `app/law/[act]/...`, `app/contracts/[id]/layout.tsx` |
| **Partial Prefetching.** A `<Link>` prefetches the reusable static shell of its route, not the content that depends on the address. | All links |
| **Pages you leave are kept, not unmounted.** Next hides them with React's `<Activity>` (the bundled docs say up to 3 routes). State and DOM survive; effects are cleaned up on hide and run again on show. | `ask-screen.tsx`, `chat/conversation.tsx`, `contracts-screen.tsx` |
| **Middleware is now called Proxy.** | `proxy.ts` |
| **`window.history.pushState` / `replaceState` are integrated with the router,** so `usePathname` updates without loading anything from the server. | `conversation-address.ts` |
| **Error boundaries receive a `retry` prop.** | `app/law/error.tsx` |

The "pages you leave are kept" row explains a lot of otherwise odd code: effects that must not run twice for the same work check a ref, layout-effect cleanups drop half-finished progress, and `/ask` resets itself when a different user appears.

---

## 3. Routes

| Address | Access | Rendering | What it shows |
|---|---|---|---|
| `/` | public | Server Component with client islands | Landing page: ask box, specimen answer, example Queries, how it works, Acts, Trust labels |
| `/ask`, `/ask?q=…` | signed in | Server reads `q`, then the client `AskScreen` | Ask a Query, watch its Stages, read the answer |
| `/contracts` | signed in | Client `ContractsScreen` | Upload a Contract; list and delete Contracts |
| `/contracts/[id]` | signed in | Client `ContractView`, drawn by the layout | Moves on to the latest Contract conversation, or `new` |
| `/contracts/[id]/conversations/[cid]` | signed in | Same screen | One Contract conversation (`cid` may be `new`) |
| `/law` | public | Server, cached | Every Act with its Provision count |
| `/law/[act]` | public | Server, cached | One Act's Provisions grouped by chapter |
| `/law/[act]/[number]` | public | Server, cached | One Provision in full |

### How a route is protected

`proxy.ts` wraps `clerkMiddleware` and calls `auth.protect()` when `needsSignIn(pathname)` is true. The rule is one regular expression in `lib/protected-routes.ts`:

```ts
const PROTECTED = /^\/(ask|contracts)(\/|$)/;
```

A signed-out visitor is sent to sign in and then back to where they were, with the Query in `/ask?q=…` kept. The app has no `/sign-in` page of its own and the source sets no sign-in URL, so where that redirect lands is decided by the Clerk configuration.

This is only an optimistic check that stops a signed-out visitor seeing an empty screen. The real check is the backend verifying the bearer token on every request.

---

## 4. Component map

```
app/layout.tsx                     <html>, fonts, theme script, <ClerkProvider>
│
├─ page.tsx → landing-page.tsx
│    AccountNav · ThemeToggle · AskBox · Stamp
│
├─ ask/page.tsx → ask/ask-screen.tsx
│    SiteHeader · StageList · Answer | Refusal
│
├─ contracts/page.tsx → frame.tsx (SiteHeader, footer)
│    contracts-screen.tsx
│    StageList · DeleteContract → ConfirmDelete · SignInAgain
│
├─ contracts/[id]/layout.tsx       SiteHeader (compact)
│    contract-view.tsx             <ClauseJumps>
│    ├─ Sidebar → ConversationList → ConfirmDelete
│    ├─ Tabs
│    ├─ Panel "chat"     ContractConversation → chat/Conversation
│    │                   StageList · Answer | Refusal · QuestionBox
│    ├─ Panel "brief"    BriefView (contract-brief.tsx)
│    │                   ClauseQuote · CitationCard · WhereLabel
│    └─ Panel "contract" ClauseItem list · DeleteContract
│
└─ law/layout.tsx                  SiteHeader (without "Your Contracts"), disclaimer
     page.tsx → acts-view.tsx
     [act]/page.tsx → act-view.tsx
     [act]/[number]/page.tsx → provision-view.tsx
     loading-note.tsx · error.tsx · not-found.tsx
```

Shared pieces in `app/`:

| File | Component | Used by |
|---|---|---|
| `site-header.tsx` | `SiteHeader`: wordmark, section links, `AccountNav`, `ThemeToggle`. `compact` is the one-row Contract page version | All screens except the landing page |
| `account-nav.tsx` | `AccountNav`: "Sign in" or Clerk's user button | Headers |
| `theme-toggle.tsx` | `ThemeToggle` | Headers |
| `ask-box.tsx` | `AskBox` (landing page form) and the shared button and field class names | Landing; the classes everywhere |
| `answer-view.tsx` | `Answer`, `Refusal` | `/ask`, Contract conversations |
| `stage-list.tsx` | `StageList`: Stages done, running and failed | `/ask`, upload, Contract conversations |
| `stamp.tsx` | `Stamp`: a Trust label | Answers, landing page |
| `citation-card.tsx` | `CitationCard`: one Citation with its Provision's text | Answers, Contract brief |
| `provision-notes.tsx` | Repealed and model Act warnings, links to replacements | Citation cards, `/law` |
| `clause-links.tsx` | `ClauseJumps`, `ClauseLink`, `LinkedText`, `ClauseItem` | Contract page (plain text elsewhere) |
| `clause-quote.tsx` | `ClauseQuote`, `WhereLabel` | Clause references in answers and the brief |
| `return-bar.tsx` | `ReturnBar`: the "Back to …" bar | After a jump down the page |

Files without a `"use client"` line (for example `stage-list.tsx` or `contract-brief.tsx`) run on the client when a client component imports them.

---

## 5. Talking to the backend

### The calls

| Caller | Request | Response |
|---|---|---|
| `AskScreen` | `POST /ask/stream` `{query}` | SSE |
| `ContractsScreen` | `GET /contracts` | JSON `ContractSummary[]` |
| `ContractsScreen` | `POST /contracts/stream` (form field `file` or `text`) | SSE |
| `ContractView` | `GET /contracts/{id}` | JSON `ContractDetail` |
| `Conversation` (for `ContractConversation`) | `GET /contracts/{id}/conversations/{cid}` | JSON `ConversationTurn[]` |
| `Conversation` (for `ContractConversation`) | `POST /contracts/{id}/ask/stream` `{query, conversation_id}` | SSE |
| `ConfirmDelete` | `DELETE /contracts/{id}` or `/contracts/{id}/conversations/{cid}` | 204 |
| `lib/law-api.ts` (Next server) | `GET /acts`, `/acts/{act}`, `/provision/{act}/{number}` | JSON |

Every browser call asks Clerk for a token with `getToken()` just before sending and adds `Authorization: Bearer <token>`. The base address is `API_URL` from `lib/api-url.ts` (`NEXT_PUBLIC_API_URL`, default `http://localhost:8000`).

Response shapes are written by hand in `lib/ask-types.ts`, `lib/contract-types.ts` and `lib/conversation-types.ts`. Nothing generates or validates them, so they must be kept in step with `backend/src/legallens/models.py`.

### Reading Server-Sent Events: `readEvents`

The browser's `EventSource` only makes `GET` requests and cannot set an `Authorization` header, so the app uses `fetch` and parses the stream itself. `readEvents(body, onEvent)` in `lib/sse.ts`:

1. Reads the body with a reader and decodes UTF-8 incrementally (`stream: true`), so a Devanagari character split across two network chunks survives.
2. Normalises `\r\n` to `\n` and splits the buffer on blank lines into frames.
3. In each frame, takes the `event:` line as the name (default `message`) and joins the `data:` lines.
4. Skips frames with no data (the backend's `: keepalive` comments) and frames whose data is not valid JSON.
5. At the end of the body, flushes a last frame that had no trailing blank line.

| Stream | Events the frontend handles |
|---|---|
| `/ask/stream` | `stage`, `answer`, `error` |
| `/contracts/stream` | `stage`, `answer`, `refusal`, `error` |
| `/contracts/{id}/ask/stream` | `stage`, `conversation`, `answer`, `error` |

Each screen treats a stream that ends without a final event as a failure. None of them sets a timeout on a streaming request.

A `stage` event is `{id, label}`. The backend writes the label (in the Query's language for answers, in English for uploads), and the frontend shows it as received. `StageList` marks the last Stage as running while loading, earlier ones as done, and the last one as failed if answering failed during it. `detectedLang` in `lib/ask-stream.ts` guesses `hi` or `en` the same way the backend does, only to set the `lang` attribute.

---

## 6. `/ask`, from typing to answer

```mermaid
sequenceDiagram
    participant U as Reader
    participant S as AskScreen
    participant K as sessionStorage
    participant B as Backend
    U->>S: types and presses Ask (or opens /ask?q=…)
    S->>K: kept answer for this user and Query?
    alt kept, and not asked again
        K-->>S: AskResponse (nothing is sent)
    else
        S->>B: POST /ask/stream + Bearer token
        B-->>S: stage … stage
        B-->>S: answer
        S->>K: keepAnswer(user, query, response)
    end
    S-->>U: Trust label, text, Citations
```

### Where a Query comes from

- Typing on `/ask` and pressing Ask (or Cmd/Ctrl + Enter; plain Enter adds a line).
- The landing page's `AskBox`, example links and specimen, which navigate to `/ask?q=…` (`askHref`).
- "Ask LegalLens about this Provision" on a `/law` page (`askAboutProvision`).
- A suggested question on a refusal ("Ask this instead").
- "Ask this on the Ask a question page" in a Contract conversation.

Arriving at `/ask?q=…` sends the Query at once, unless an answer to it is already kept. The textarea stops at 2,000 characters (`MAX_QUERY`, the backend's limit) and shows a countdown for the last 200.

### State in `AskScreen`

The address is the source of truth. The component holds:

| State | Meaning |
|---|---|
| `query` | Text in the box |
| `asked` | The attempt in progress or on show: `{q, again}`. A **new object per attempt**, so identity tells attempts apart |
| `progress` | Stages received, tagged with the attempt they belong to |
| `outcome` | How the attempt ended: error, `unauthorized`, `longWait`, `failedStage`, `fresh` |
| `owner` | The Clerk user id whose kept answers are shown |
| `editing` | Whether the folded question has been opened back into the form |

`again: false` means "from the address": a kept answer will do. `again: true` means the reader pressed Ask, a suggestion or Try again: send it even if an answer is kept.

When `initialQuery` (from the address) changes, the component updates its state during render, so back and forward show the matching Query. `send` sets the state first and then calls `router.push`, and the later address change is recognised as the same Query, so it is not submitted twice.

The fetch lives in one effect:

- It waits until Clerk has loaded (`isLoaded`); meanwhile the screen says "Loading…".
- It does nothing if this attempt has already settled (`settled` ref), so a page shown again does not re-send.
- Its cleanup aborts the request. A new Query, leaving the page or unmounting all cancel; showing the page again restarts an unfinished attempt.

### Keeping answers: `lib/kept-answers.ts`

So that going back, reloading or revisiting does not spend another request, `/ask` keeps what it has shown in the tab's `sessionStorage`:

| Item | Detail |
|---|---|
| Key | `legallens.ask.answers.v1` (bump the version if `AskResponse` changes shape) |
| Value | `{ user, answers: [[query, AskResponse], …] }` |
| Matched by | The exact trimmed Query text, for the same user id |
| Limit | 20; the one kept longest ago is dropped |
| Stored | Every `answer` event, including refusals and "no supporting source" replies |
| Not stored | Errors, and unfinished attempts |
| If storage is blocked or full | The same JSON is held in a module variable for as long as the page lives |
| Cleared | When the tab's session ends. A different user sees none of it, and the first answer kept for them replaces it. **Signing out does not clear it** |

The rendered answer is read from this store with `useSyncExternalStore`. The store never announces changes; a state change always follows a write and causes the re-read.

Repeating a Query keeps the earlier answer on screen while the new one streams. If the repeat comes back with Trust label `none` while the kept answer had support, the kept one stays and the screen says that this time no source was found (`foundNothing`). A temporary outage therefore cannot overwrite a good answer. Any other new reply, including a refusal, replaces it.

A user switching accounts in the same tab resets the screen to the address. A session merely ending leaves `owner` as it was, so what is on screen stays.

### Errors, rate limits and caps

`errorMessage(status, retryAfter)` in `lib/ask-stream.ts` words them.

| What happened | What the reader sees | Action offered |
|---|---|---|
| `fetch` threw, no body, or the stream stopped early | Could not reach the service | Try again |
| 401, and Clerk says signed out | Session expired, sign in again to ask your question | Sign in again (a modal that returns to this Query) |
| 401, still signed in | Could not confirm your sign-in | Try again |
| 429 with `Retry-After` over 60 seconds | Try again in "5 hours 30 minutes" (`waitText`, rounded up) | Try again, styled quietly because it would fail now |
| 429 otherwise | Wait a minute | Try again |
| 5xx, or an `error` event | Service unavailable; the running Stage is marked failed | Try again |
| 422 | The question could not be processed | Try again |

`/ask` is limited by the backend's per-user rate limit (per minute and per rolling 24 hours). The **daily caps** apply to Contract uploads and Contract conversation Queries, not to `/ask`. See [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md). The browser can only read `Retry-After` because the backend lists it in CORS `expose_headers`.

### The screen around the answer

Once a Query is asked, the form folds into the Query as the page heading, with an Edit button. A visually hidden `role="status"` line announces that a reply has arrived. "Ask another question" returns to an empty form. The disclaimer sits beside an answer, or in the footer when there is none.

---

## 7. Rendering an answer

`Answer` and `Refusal` (`app/answer-view.tsx`) are shared by `/ask` and Contract conversations.

### Order on screen

1. Trust label (`Stamp`), the number of Citations checked against the statute text, and an explanation for the weaker labels (`TRUST_NEEDS_EXPLANATION`). The wording lives in `lib/trust-labels.ts`.
2. The answer text, split into paragraphs on blank lines, with `lang` set from `answer_language`.
3. The disclaimer and "Copy answer".
4. "From your Contract" (Clause references), Citations, then web sources (title and site name).

In a Contract conversation, `foldSources` hides item 4 behind a "Sources: 1 Clause, 2 Citations" button, which also says how many are repealed.

### The reveal

A fresh answer fades in word by word (`useReveal`), timed to finish in about 800 ms however long it is. Words split only on whitespace, so Hindi graphemes stay whole, and the full text is in the DOM from the start. The sources and the links appear once it has "settled". Clicking the text (unless selecting it) or pressing Escape skips the reveal. It is off for answers already read (`instant`) and under `prefers-reduced-motion`.

### Linking Provision mentions to Citation cards

The backend returns plain text plus a structured `citations` list. The frontend finds the mentions itself (`lib/mentions.ts`):

1. `splitMentions` runs three regular expressions: Act then number ("IPC 302", "BNS section 103", "Indian Contract Act, Section 74"), number then Act ("section 103 of the BNS", "धारा 103 BNS"), and Articles ("Article 21", "अनुच्छेद 21", always the Constitution).
2. **Only Provisions in this answer's own Citation list match** (plus the repealed ones those Citations point back to), so every chip has somewhere to go and nothing unverified is turned into a link. The number is compared without regard to letter case, and the card's own spelling is used.
3. Overlaps are resolved by keeping the earlier, longer match.

The Act aliases are copied from `ACT_ALIASES` in `backend/src/legallens/refs.py` (the frontend adds "constitution of india"). A new Act needs both lists updated, and `CORPUS_ACTS` in `lib/corpus.ts`.

Each match is drawn as:

- **An in-force or model Provision:** a violet chip (a `span` with `role="button"`, because a real button cannot wrap across lines).
- **A repealed Provision:** struck through in red. The first time it is named, a note in the answer's language follows with the replacement ("repealed, now BNS 103"). `repealedProvisions` builds this from `superseded_by` on repealed Citations and `supersedes` on in-force ones. A repealed Provision that is not itself cited is struck through but not clickable.

Pressing a chip (`goToCitation`) opens that card, scrolls it to the top and focuses it. `flushSync` makes the card open before the scroll is measured. On `/ask` (`offerReturn`) a `ReturnBar` offers the way back to the mention. Card ids come from `cardId(citation, scope)`; the `scope` prefix (`turn-3-`, `brief-`) keeps two cards for one Provision apart on the same page.

`CitationCard` shows the Provision's name, chapter and Status, its warnings, a link to `/law`, and the verbatim text on demand. `provisionText` (`lib/provision-text.ts`) joins the line breaks that only came from the printed page and keeps those that start a sub-section, proviso, Explanation or Illustration. It changes no words.

### Linking Clause references

Clause links exist only inside `<ClauseJumps>`, which only the Contract page renders. It is given the Contract's real Clause numbers.

- Every Clause reference (`ClauseQuote`) is labelled "Your Contract, Clause 4.1", so it is never mistaken for a Citation. Its number is a `ClauseLink`.
- `LinkedText` also links mentions in running text ("Clause 4.1", "Clauses 2, 3 and 4", "खंड 7(a)") in answers, refusals, the brief and the Clauses themselves. It skips numbers the Contract does not have, a Clause's link to itself, and "clause 3 of the … Act", which is a clause of an Act. "Section" and "Article" are never treated as Clause mentions.
- Clause `0` is shown as "Recitals and parties".

Following a link switches to the Contract tab, marks the Clause and shows "Back to the answer" (or the brief section it came from). It pushes **one** history entry, marked `clauseJump`, however many Clauses are then visited, so the browser's Back returns to the start. Opening `…#clause-4` directly jumps there once the Contract has loaded. A modified click opens the link normally.

### Copy answer

`answerAsText` (`lib/answer-text.ts`) builds plain text: the question, Trust label, answer, quoted Clauses, each Citation in full with a link to this site's `/law` page, web sources and the disclaimer. A repealed or model Act Citation is flagged. The outcome is announced as "Copied" or "Could not copy".

### Refusals

`Refusal` shows the reason and, if there is one, a suggested question. On `/ask` one press asks it. In a Contract conversation it is only put in the question box. When the response has `redirect_to_ask`, a link asks the same Query on `/ask`.

---

## 8. The law browser (`/law`)

```
page → params (inside Suspense) → getActs / getAct / getProvision  ("use cache")
                                    → backend → view component
                                    → null → notFound()
                                    → thrown → law/error.tsx
```

`lib/law-api.ts` holds three cached functions. Each starts with `"use cache"` and `cacheLife("hours")`, which in this version of Next means:

| Setting | Value | Meaning |
|---|---|---|
| `stale` | 5 minutes | The browser may reuse what it has without asking |
| `revalidate` | 1 hour | After this the entry is refreshed in the background |
| `expire` | 1 day | After this with no requests, the next one waits for fresh data |

The cache key includes the function and its arguments, so each Act and Provision has its own entry.

- **Not found is a result.** A 404 becomes `null`, is cached like any other value, and the page calls `notFound()` (`law/not-found.tsx`, "Not in the Corpus").
- **Failures are thrown,** so they are not cached. `law/error.tsx` explains that the service may be waking up and offers Try again. Each read times out after 15 seconds.
- **`/law` is never read during the build:** its page calls `connection()` first. The other two depend on route params.
- After a Corpus rebuild, old text can be served until the cache refreshes.
- The default cache is in memory. Next's bundled docs warn that on serverless hosting entries may not persist between requests.

The views: `ActsView` strikes through repealed Acts and names the replacement (`REPLACED_BY`); `ActView` groups consecutive Provisions by chapter, showing each one's first line; `ProvisionView` shows the full text, Status warnings, links to superseding or superseded Provisions and "Ask LegalLens about this Provision". Act names and numbers go into addresses URL-encoded (`lawHref`) and are decoded by `decodeParam`.

---

## 9. The Contract screens

Server behaviour (intake, Clause splitting, the brief, answering, storage) is in [CONTRACTS.md](CONTRACTS.md).

### The list and upload: `/contracts`

`contracts-screen.tsx` has the upload form and "Your Contracts". On very wide screens the list moves into the left margin.

Before uploading, the page states what the user gets, what LegalLens keeps and what Google receives (`UPLOAD_TERMS`; the comment there says to revisit the Google wording if the deployed key gets billing).

**Choosing the input.** Either a file (picker or drag and drop) or pasted text. `fileFailure` rejects early a file that is neither PDF nor DOCX (by name or type), is empty, or is over 20 MB (`MAX_UPLOAD_MB`, mirroring the backend). The backend checks again.

**Running.** `upload` posts `FormData` to `/contracts/stream` and shows the Stages.

| Ending | What the screen does |
|---|---|
| `answer` | A "Your Contract brief is ready" block with a link, which takes focus; the form clears; the list reloads |
| `refusal` | Shows the backend's message (for example, not a Contract, or not in English) |
| `error` event | Service unavailable, failed Stage marked, Try again |
| Connection lost or stream ends early | "Could not reach", then **reloads the list**, because the Contract may have been saved anyway |
| 401 | Sign in again, or try again with a fresh token (`skipCache`) |
| 413 | File too large (the file is cleared), or text too large |
| 429 with `X-Limit-Scope: daily` | Daily limit and time until midnight UTC; no Try again, but a way to the existing Contracts or to `/ask` |
| Other 429 | Wait a minute |
| 422 | Asks for a file or the pasted text |
| Any other refused status | Service unavailable, Try again |

While uploading, the file and text are held still, a second press is ignored, and a `beforeunload` handler makes the browser ask before the tab is closed or reloaded. Moving to another page inside the app does **not** stop the upload. "Cancel upload" aborts the request and warns that it may still count towards today's limit.

### Deleting

`ConfirmDelete` serves Contracts and Contract conversations. The first press only asks; "Yes, delete" sends the `DELETE`. A 404 counts as success (already gone). A refused token is retried with `skipCache`. Escape cancels, and focus is moved deliberately at every step.

`DeleteContract` wraps it. When a Contract is deleted from its own page, `noteDeleted` stores its title in a module variable (`deleted-notice.ts`), the app navigates to `/contracts`, and the list calls `takeDeleted` to remove the row and announce it.

### The Contract page

`ContractView` is rendered by `contracts/[id]/layout.tsx`, not by the two `page.tsx` files, which return `null` and exist only so the addresses are real. Keeping the screen in the layout means switching conversations does not remount or refetch it.

It loads `GET /contracts/{id}` once (again if Next re-shows a kept page) and puts the title in the browser tab (`useTabTitle`). The window is filled: a sidebar of Contract conversations (a drawer under 64rem) and three tabs.

| Tab (UI label) | Content |
|---|---|
| Chat | The open Contract conversation |
| Brief | `BriefView`: parties, purpose, Flagged clauses, key terms, obligations. Absent for a Contract with no brief |
| Contract | Dates and counts, every Clause verbatim, then Delete |

All panels stay mounted. The hidden ones are `invisible` and `inert`, so each keeps its scroll position and an answer keeps streaming while another tab is in front.

In the brief, a Provision cited by several Flagged clauses has one full Citation card under the first; the others link to it.

### Conversation addresses

`useOpenConversation` (`conversation-address.ts`) derives the open conversation from the path.

| Address or event | Result |
|---|---|
| `/contracts/{id}` | `replaceState` to the latest conversation, or to `new` |
| Click in the list, or "New conversation" | `pushState`; nothing is loaded from the server. Back and forward work |
| First answer in `new` | The `conversation` event gives the id; `replaceState` to it, and the screen is **not** remounted |
| Older history entries that say `new` | Still show the conversation that `new` became (`savedAs`) |
| "New conversation" while already on an unsaved one | Starts it afresh |
| The open conversation is deleted | Back to `/contracts/{id}`, which leads to the latest left |
| A Query finds the conversation gone (404) | It carries on as `new` |

The hook returns a `key` that changes only when a **different** conversation is opened. `ContractConversation` is keyed by it, so nothing leaks between conversations. The list is updated locally (`saved`, `deleted`, `gone`) rather than refetched. Its entries are real links, so they can be opened in a new tab.

### Asking in a Contract conversation

The chat itself is in `app/chat/` and knows nothing of Contracts: `conversation.tsx` (messages, loading, asking), `question-box.tsx`, and the sidebar (`sidebar.tsx`, `conversation-list.tsx`). `contract-conversation.tsx` gives `Conversation` the Contract's addresses, empty state and error wording.

1. A saved conversation loads its turns and scrolls to the latest question.
2. An empty one offers up to three starter questions (`starter-questions.ts`: fixed English wording, first about Flagged clauses, then general ones; no model call), a link to the brief, and a Hindi invitation.
3. `QuestionBox`: Enter sends, Shift+Enter adds a line, input-method composition is respected, and the box grows with its text.
4. `ask` shows the question at the top of the view with its Stages. While one is being answered the button reads "Ask this instead"; a new Query aborts the previous one.
5. On `conversation`, the list and address are updated. On `answer`, the turn is appended and focus returns to the box unless the reader moved elsewhere.

A Follow-up needs nothing special from the client: it sends the Query and `conversation_id`, and the backend supplies the history.

| Failure | What happens |
|---|---|
| 404 with a conversation id | "Could not find that conversation", the conversation becomes `new`, Try again starts one |
| 404 without one | The Contract was not found |
| 429 daily | Daily limit message with the reset time (Try again is still shown) |
| Anything else | `errorMessage(status)`; the failed Stage is marked; Try again |

Leaving the page or switching conversation aborts the request, and the unfinished question disappears. Unlike `/ask`, it is not restarted. Contract answers are never put in browser storage; they are reloaded from the backend.

---

## 10. Clerk in the browser

| Where | What it does |
|---|---|
| `app/layout.tsx` | `<ClerkProvider>` around the whole app |
| `proxy.ts` | Server-side `auth.protect()` for `/ask` and `/contracts` |
| `AccountNav` | Nothing until Clerk loads (no "Sign in" flash), then `SignInButton` or `UserButton` |
| Screens | `useAuth()` for `getToken`, `isLoaded`, `isSignedIn`, `userId` |
| `SignInAgain` | A **modal** sign-in with a forced return address, so a chosen file or pasted text is not lost |
| `sessionMessage` | Words a 401 differently when Clerk says signed out than when it still has a session |

The app never stores a token. It asks Clerk each time, and Clerk returns a cached one or a fresh one if it is about to expire. How the backend verifies it is in [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md). Whatever cookies or storage the Clerk SDK itself uses are managed by Clerk and not by this code.

---

## 11. Everything kept on the client

| Where | What | Written | Cleared |
|---|---|---|---|
| `localStorage["theme"]` | `"light"` or `"dark"` | When the theme toggle is pressed | Never by the app |
| `sessionStorage["legallens.ask.answers.v1"]` | User id, up to 20 Queries and their full responses, in plain text | When `/ask` receives an answer | With the tab session; replaced when another user keeps an answer |
| Module memory | Unsaved answers fallback; the "Contract deleted" note | | On page load; the note once read |
| React state in kept pages | Form drafts, loaded Contracts and conversations, opened cards | | On reload, or when Next drops the page |
| History state and the address | `clauseJump`; the open conversation id; `/ask?q=<Query>` | Navigation | Browser history |

Nothing about a Contract is written to `localStorage` or `sessionStorage` by the app. Note that the `/ask` Query is part of the address, so it is in browser history and reaches the Next.js server with the page request. The wider privacy picture is in [DATA_FLOW.md](DATA_FLOW.md).

---

## 12. Styling and theming

Colours are CSS variables on `:root` in `app/globals.css`, exposed to Tailwind with `@theme inline` (`bg-paper`, `text-ink`, `text-stamp` and so on). The same file defines the `mouse:` variant, the `measure` utility, the Trust stamp variants, the Stage and reveal animations and their reduced-motion overrides. What the colours and fonts mean is in [DESIGN.md](../../DESIGN.md).

Theme selection:

1. With no choice saved, a `prefers-color-scheme` media query follows the device.
2. The toggle sets `data-theme` on `<html>`, which overrides the media query, and saves it.
3. An inline script in `<head>` applies a saved choice before first paint, so there is no flash (`suppressHydrationWarning` on `<html>` allows the difference from the server's HTML).
4. `ThemeToggle` reads the current theme with `useSyncExternalStore`, watching the attribute and the media query. The server renders it as light.

Fonts are loaded with `next/font` as CSS variables: Anek for the interface, Tiro for law and quotations, both covering Devanagari.

---

## 13. Testing

```bash
cd frontend
npm test            # vitest run
npm run lint        # eslint
npm run typecheck   # tsc --noEmit
```

`typecheck` uses the global `PageProps` and `LayoutProps` types that Next generates, so on a fresh checkout run `next typegen`, `next dev` or `next build` first.

`vitest.config.ts` runs in jsdom with globals and the `@` alias. `vitest.setup.ts` mocks `@clerk/nextjs` (a signed-out visitor unless a test says otherwise) and `matchMedia` (reduced motion, so answers appear at once). The backend is replaced by stubbing `fetch`; `next/navigation` is mocked where needed.

| Test file | Covers |
|---|---|
| `app/ask/ask-screen.test.tsx` | Streaming and Stages, frames split across chunks, errors, kept answers, kept (`Activity`) pages, user changes, reveal, mentions, copy, repealed notes, Back to answer |
| `app/contracts/contracts-screen.test.tsx` | List, upload, file checks, cancel, daily cap, expired session, delete and focus |
| `app/contracts/[id]/contract-view.test.tsx` | Page parts, brief, Clauses, Clause links, tab title, delete |
| `app/contracts/[id]/contract-conversation.test.tsx` | Loading, asking, errors, limits, Hindi, keyboard, scroll and focus, starter questions |
| `app/contracts/[id]/conversations.test.tsx` | Addresses, switching, deleting, cancellation, drawer |
| `app/contracts/frame.test.tsx` | Landmarks |
| `app/law/law-views.test.tsx` | The three view components |
| `app/landing-page.test.tsx`, `app/account-nav.test.tsx` | Landing page, sign-in states |
| `proxy.test.ts`, `lib/protected-routes.test.ts` | Which paths need sign-in |
| `lib/answer-text.test.ts`, `mentions.test.ts`, `provision-text.test.ts`, `refs.test.ts` | Pure functions |

Two helpers support the Contract tests: `fake-address.ts` (a `usePathname` that follows `history` writes) and `fake-backend.ts` (an in-memory `/contracts` API with hand-driven SSE streams).

`lib/sse.ts`, `lib/kept-answers.ts` and `lib/daily-cap.ts` have no test files of their own; the screen tests exercise them. `lib/law-api.ts` (the caching) has no test, and the repository has no browser end-to-end suite or CI workflow.

---

## 14. Running it and environment variables

```bash
cd frontend && npm install && npm run dev   # http://localhost:3000
```

Put these in `frontend/.env.local` (git-ignored):

| Variable | Read by | Notes |
|---|---|---|
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Clerk, browser and server | Your instance's publishable key |
| `CLERK_SECRET_KEY` | Clerk on the Next server | Secret |
| `NEXT_PUBLIC_API_URL` | `lib/api-url.ts` and `lib/law-api.ts` | Default `http://localhost:8000`. Defined separately in both files |

`NEXT_PUBLIC_` values are fixed at build time, so changing one needs a rebuild. The backend must list the site's origin in `CORS_ORIGINS` and `CLERK_AUTHORIZED_PARTIES` (both default to `http://localhost:3000`). The planned deployment is Vercel with root directory `frontend` (see `README.md` and `scripts/deploy-wizard.sh`).

---

## 15. Limitations and surprising behaviour

- **The 24-hour limit is worded wrongly in Contract conversations.** `refusedMessage` in `contract-conversation.tsx` calls `errorMessage(res.status)` without `Retry-After`, so any non-daily 429 says "wait a minute", even when the rolling 24-hour rate limit needs hours.
- **Not every Query box enforces 2,000 characters.** The landing `AskBox` and the Contract `QuestionBox` set no `maxLength`; a longer Query gets a 422 and a general message.
- **401 handling is uneven.** `/ask` and Contract conversations retry without `skipCache`, unlike upload and delete. A Contract conversation and the Contract page offer no sign-in button.
- **A Contract page that fails to load has no Try again,** only a link back to the list.
- **A lost connection after the answer is saved is not noticed.** In a Contract conversation, Try again asks a second time, which can leave a duplicate turn or a second conversation that appears after a reload. Upload guards against this by reloading its list; conversations do not.
- **A cancelled or failed Contract conversation Query still uses the daily cap** (a backend choice), and the screen does not say so.
- **Kept `/ask` answers outlive sign-out** in the tab's `sessionStorage`.
- **A "no supporting source" reply is kept too.** Reloading shows it again; pressing Edit and then Ask sends the Query afresh.
- **A link to `/ask?q=…` sends the Query as soon as it opens,** which counts against the rate limit.
- **Only `/ask` explicitly resets when a different user appears.** The Contract screens rely on refetching and on the backend's checks; what a kept Contract page shows after switching accounts without a reload has not been verified.
- **Mention linking is pattern matching.** A number must sit next to the Act name or section word. "BNS की धारा 103" is not linked, nor is the second number in "BNS 101 and 103".
- **A `/law` Provision page runs the text together.** `ProvisionView` prints the stored text without preserving line breaks (a test asks for this, because the source breaks fall mid-sentence), while a Citation card uses `provisionText` to keep sub-sections apart.
- **All `/law` pages share one tab title.**
- **The drawer's backdrop ignores the theme toggle.** `sidebar.tsx` uses Tailwind's `dark:` variant, which by default follows the device, and `globals.css` does not redefine it for `data-theme`. With a theme that differs from the device's, the backdrop colour is wrong.
- **Once a theme is chosen,** the interface offers no way to go back to following the device.
- `frontend/README.md` is still the `create-next-app` template (it mentions a font the app does not use), and the SVGs in `frontend/public/` are not referenced by the source.

---

## 16. File map

```
frontend/
├─ next.config.ts          cacheComponents, partialPrefetching, Tailwind loader
├─ vitest.config.ts        jsdom, globals, @ alias
├─ vitest.setup.ts         Clerk and matchMedia mocks
├─ eslint.config.mjs · tsconfig.json · package.json · AGENTS.md
└─ src/
   ├─ proxy.ts                    sign-in check for /ask and /contracts
   ├─ lib/
   │  ├─ api-url.ts               backend address (browser)
   │  ├─ sse.ts                   readEvents
   │  ├─ ask-stream.ts            detectedLang, errorMessage
   │  ├─ daily-cap.ts             Retry-After, daily-cap wording
   │  ├─ kept-answers.ts          sessionStorage of /ask answers
   │  ├─ ask-types.ts             /ask and law response shapes
   │  ├─ contract-types.ts        Contract response shapes
   │  ├─ conversation-types.ts    saved conversation shapes
   │  ├─ law-api.ts               cached server reads of the law
   │  ├─ corpus.ts                Act names, example Queries, address helpers
   │  ├─ mentions.ts              Provision mentions in answer text
   │  ├─ refs.ts                  parse "<Act> <number>" references
   │  ├─ provision-text.ts        tidy a Provision's line breaks
   │  ├─ answer-text.ts           copy as text, disclaimer, clauseName
   │  ├─ trust-labels.ts          Trust label wording
   │  ├─ contract-facts.ts        "Uploaded … · about 3 pages · 12 Clauses"
   │  └─ protected-routes.ts      needsSignIn
   └─ app/
      ├─ layout.tsx · globals.css · favicon.ico
      ├─ page.tsx · landing-page.tsx
      ├─ site-header.tsx · account-nav.tsx · theme-toggle.tsx
      ├─ ask-box.tsx · stage-list.tsx · stamp.tsx · return-bar.tsx
      ├─ answer-view.tsx · citation-card.tsx · provision-notes.tsx
      ├─ clause-links.tsx · clause-quote.tsx
      ├─ ask/
      │  └─ page.tsx · ask-screen.tsx
      ├─ chat/
      │  ├─ conversation.tsx · question-box.tsx
      │  └─ sidebar.tsx · conversation-list.tsx
      ├─ contracts/
      │  ├─ layout.tsx · page.tsx · frame.tsx · contracts-screen.tsx
      │  ├─ confirm-delete.tsx · delete-contract.tsx · deleted-notice.ts
      │  ├─ sign-in-again.tsx
      │  └─ [id]/
      │     ├─ layout.tsx · page.tsx · conversations/[cid]/page.tsx
      │     ├─ contract-view.tsx · tabs.tsx · contract-brief.tsx
      │     ├─ conversation-address.ts
      │     ├─ contract-conversation.tsx · starter-questions.ts
      │     └─ fake-address.ts · fake-backend.ts      (test helpers)
      └─ law/
         ├─ layout.tsx · page.tsx · acts-view.tsx
         ├─ [act]/page.tsx · act-view.tsx
         ├─ [act]/[number]/page.tsx · provision-view.tsx
         └─ loading-note.tsx · error.tsx · not-found.tsx
```
