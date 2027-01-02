# LegalLens: the frontend

How the web app in `frontend/` works: its routes and components, how it calls the backend and reads streamed answers, how sign-in works in the browser, what it keeps on the client, and how it is tested. Terms such as Query, Provision, Citation, Point, Marker, Law conversation, Follow-up, Stage and Trust label are defined in [GLOSSARY.md](../../GLOSSARY.md).

This file does not repeat the visual design or the product rules: see [DESIGN.md](../../DESIGN.md) and [PRODUCT.md](../../PRODUCT.md). For the backend routes see [API_ROUTES.md](API_ROUTES.md), for the answering loop [pipeline.md](pipeline.md), and for token checks, the database and limits [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md).

Paths below are relative to `frontend/src/` unless they say otherwise.

---

## 1. At a glance

```mermaid
flowchart LR
    subgraph Browser
        UI[React screens<br/>/ , /ask]
        CK[Clerk SDK<br/>session token]
        UI --- CK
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

1. **The browser calls the backend directly.** There are no Next.js API routes or Server Actions. `/ask` calls the FastAPI service from the browser, so the backend must allow the site's origin through CORS.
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
| **Cache Components.** Data is fetched per request unless a function opts in with `"use cache"` or `"use cache: remote"`. Next prerenders a static shell and streams the rest into `<Suspense>` boundaries. | `lib/law-api.ts`, the `/law` pages |
| **Route params and search params are only known per request,** so they are read inside `<Suspense>`. | `app/ask/layout.tsx`, `app/law/[act]/...` |
| **A route that exports `generateStaticParams` keeps its finished pages.** The first visit to an address gets the static shell and the rest streamed in; Next then stores the whole page and serves that. Without the export, every visit streams. | `app/law/[act]/page.tsx` |
| **Partial Prefetching.** A `<Link>` prefetches the reusable static shell of its route, not the content that depends on the address. | All links, except that those to `/ask` wait until the reader is signed in (`ask-link.tsx`) |
| **Pages you leave are kept, not unmounted.** Next hides them with React's `<Activity>` (the bundled docs say up to 3 routes). State and DOM survive; effects are cleaned up on hide and run again on show. | `ask/address.ts`, `ask/conversation.tsx` |
| **Middleware is now called Proxy.** | `proxy.ts` |
| **`window.history.pushState` / `replaceState` are integrated with the router,** so `usePathname` updates without loading anything from the server. | `ask/address.ts` |
| **Error boundaries receive a `retry` prop.** | `app/law/error.tsx` |

The "pages you leave are kept" row explains a lot of otherwise odd code: effects that must not run twice for the same work check a ref, layout-effect cleanups drop half-finished progress, and `/ask` resets itself when a different user appears or when it is returned to as a new question.

---

## 3. Routes

| Address | Access | Rendering | What it shows |
|---|---|---|---|
| `/` | public | Server Component with client islands | Landing page: ask box, specimen answer, example Queries, how it works, Acts, Trust labels |
| `/ask`, `/ask?q=…`, `/ask?packed=…` | signed in | Client `AskView`, drawn by the layout | A new question; with a Query in the address, asks it at once |
| `/ask/[id]` | signed in | Same screen | One Law conversation |
| `/sign-in`, `/sign-up`, and the addresses below them | public | Static frame, with Clerk's form on the client | The sign-in and sign-up forms beside Article 14, and the Query the visitor had asked, if any |
| `/law` | public | Server, cached | Every Act with its Provision count |
| `/law/[act]` | public | Server, kept whole after the first visit | One Act's Provisions grouped by chapter |
| `/law/[act]/[number]` | public | Server, cached | One Provision in full |

### How a route is protected

`proxy.ts` wraps `clerkMiddleware` and calls `auth.protect()` when `needsSignIn(pathname)` is true. The rule is one regular expression in `lib/protected-routes.ts`:

```ts
const PROTECTED = /^\/ask(\/|$)/;
```

A signed-out visitor is sent to sign in and then back to where they were, with the Query in `/ask?q=…` kept. The redirect goes to this app's own `/sign-in`, which carries the return address as `redirect_url`. `SIGN_IN_PATH` and `SIGN_UP_PATH` in `lib/protected-routes.ts` name the two pages, and both `proxy.ts` and `<ClerkProvider>` are given them; without that, Clerk uses the pages on its own site.

This is only an optimistic check that stops a signed-out visitor seeing an empty screen. The real check is the backend verifying the bearer token on every request.

---

## 4. Component map

```
app/layout.tsx                     <html>, fonts, theme script, <ClerkProvider>
│
├─ page.tsx → landing-page.tsx
│    AccountNav · ThemeToggle · AskBox · Stamp
│
├─ sign-in/[[...sign-in]]/page.tsx · sign-up/[[...sign-up]]/page.tsx
│    SignInFrame                   AskedQuery · Clerk's form · Article 14 · ThemeToggle
│
├─ ask/layout.tsx
│    ask-view.tsx                  SiteHeader (compact)
│    ├─ Sidebar → ConversationList → ConfirmDelete
│    └─ Conversation               StageList · Answer | Refusal · QuestionBox
│
└─ law/layout.tsx                  SiteHeader, disclaimer
     page.tsx → acts-view.tsx
     [act]/page.tsx → act-view.tsx
     [act]/[number]/page.tsx → provision-view.tsx
     loading-note.tsx · error.tsx · not-found.tsx
```

Shared pieces in `app/`:

| File | Component | Used by |
|---|---|---|
| `site-header.tsx` | `SiteHeader`: wordmark, section links, `AccountNav`, `ThemeToggle`. `compact` is the one-row version of the full-window Ask page, whose links move into the drawer on phones | All screens except the landing and sign-in pages |
| `ask-link.tsx` | `AskLink`: a link to `/ask` that is prefetched only once the reader is signed in. Without a session the prefetch would only be redirected to the sign-in page | Landing page, `SiteHeader`, `/law` Provision pages |
| `account-nav.tsx` | `AccountNav`: "Sign in" or Clerk's user button | Headers |
| `theme-toggle.tsx` | `ThemeToggle` | Headers |
| `sign-in-frame.tsx` | `SignInFrame`: the header, the form's column and Article 14. `FormPlaceholder` holds the form's place, and says so if Clerk cannot load | `/sign-in`, `/sign-up` |
| `asked-query.tsx` | `AskedQuery`: the Query a visitor had asked, read from `redirect_url` by `queryAwaitingSignIn` | `SignInFrame` |
| `ask-box.tsx` | `AskBox` (landing page form) and the shared button and field class names | Landing; the classes everywhere |
| `answer-view.tsx` | `Answer`, `Refusal` | `/ask` |
| `stage-list.tsx` | `StageList`: Stages done, running and failed | `/ask` |
| `stamp.tsx` | `Stamp`: a Trust label | Answers, landing page |
| `marker.tsx` | `Markers`: the numbers that end a Point. `SourceNumber`: the same number beside a source | Answers; `SourceNumber` in the sources panel |
| `sources-panel.tsx` | `SourcesPanel`: one answer's Citations and web sources, in view with the answer | `/ask` |
| `citation-card.tsx` | `CitationCard`: one Citation with its Provision's text | The sources panel |
| `provision-notes.tsx` | Repealed (with the date, if known) and model Act warnings, links to replacements, a Provision's note. `ProvisionName`: a name that keeps "Section 103" on one line | Citation cards, `/law` |

Files without a `"use client"` line (for example `stage-list.tsx`) run on the client when a client component imports them.

---

## 5. Talking to the backend

### The calls

| Caller | Request | Response |
|---|---|---|
| `list` (for `useLawConversations`) | `GET /ask/conversations` | JSON `ConversationRef[]`, with dates the app does not use |
| `load` (for `Conversation`) | `GET /ask/conversations/{cid}` | JSON `ConversationTurn[]` |
| `ask` (for `Conversation`) | `POST /ask/stream` `{query, conversation_id}` | SSE |
| `remove` (for `ConfirmDelete`) | `DELETE /ask/conversations/{cid}` | 204 |
| `lib/law-api.ts` (Next server) | `GET /acts`, `/acts/{act}`, `/provision/{act}/{number}` | JSON |

The first four are the methods of `lib/law-conversation-requests.ts`, which makes every call from the browser. A component gets them from `useLawConversationRequests` (`ask/law-conversations.ts`). They never throw: each resolves to what it was asked for or to a named outcome, which section 6 lists.

**The token.** Each call asks Clerk for a token with `getToken()` just before sending and adds `Authorization: Bearer <token>`. After a 401 it asks for a fresh one with `skipCache`. If that is a different token, the request is sent once more; if not, or if that is refused too, the session is taken to have ended. Sending a Query twice is safe, because the backend checks the token before it counts the request or does any work.

The base address is `API_URL` from `lib/api-url.ts` (`NEXT_PUBLIC_API_URL`, default `http://localhost:8000`).

Response shapes are written by hand in `lib/ask-types.ts` and `lib/conversation-types.ts`. Nothing generates or validates them, so they must be kept in step with the backend models: `models.py` in `backend/src/legallens/core/`, `law/` and `ask/`.

### Reading Server-Sent Events: `readEvents`

The browser's `EventSource` only makes `GET` requests and cannot set an `Authorization` header, so the app uses `fetch` and parses the stream itself. `readEvents(body, onEvent)` in `lib/sse.ts`:

1. Reads the body with a reader and decodes UTF-8 incrementally (`stream: true`), so a Devanagari character split across two network chunks survives.
2. Normalises `\r\n` to `\n` and splits the buffer on blank lines into frames.
3. In each frame, takes the `event:` line as the name (default `message`) and joins the `data:` lines.
4. Skips frames with no data (the backend's `: keepalive` comments) and frames whose data is not valid JSON.
5. At the end of the body, flushes a last frame that had no trailing blank line.

| Stream | Events the frontend handles |
|---|---|
| `/ask/stream` | `stage`, `conversation`, `answer`, `error` |

A stream that ends without a final event is a failure. There is no timeout on a streaming request.

A `stage` event is `{id, label}`. The backend writes the label (in the Query's language), and the frontend shows it as received. `StageList` marks the last Stage as running while loading, earlier ones as done, and the last one as failed if answering failed during it. `detectedLang` in `lib/ask-stream.ts` guesses `hi` or `en` the same way the backend does, only to set the `lang` attribute.

---

## 6. `/ask`: Law conversations

Ask is a chat. `ask/ask-view.tsx` puts together its parts: `ask/conversation.tsx` (messages, loading, asking), and from `app/chat/` the `question-box.tsx` and the sidebar (`sidebar.tsx`, `conversation-list.tsx`). Each Query and its answer are saved by the backend to a **Law conversation**; nothing is kept in the browser. A **Follow-up** needs nothing special from the client: it sends `conversation_id`, the backend supplies the history, and the extra `follow_up` Stage shows like any other.

```mermaid
sequenceDiagram
    participant U as Reader
    participant S as AskView / Conversation
    participant B as Backend
    U->>S: types in the box (or opens /ask?q=…)
    S->>B: POST /ask/stream {query, conversation_id?}
    B-->>S: stage … stage
    B-->>S: conversation {id, title}
    S->>S: replaceState to /ask/{id}
    B-->>S: answer
    S-->>U: Trust label, text, a button for the sources
```

### Addresses

`useOpenConversation` (`ask/address.ts`) derives what to show from the address. `ask/layout.tsx` draws the screen, and the two `page.tsx` files return `null`.

| Address or event | Result |
|---|---|
| `/ask` | An empty new question: heading, Hindi offer and disclaimer |
| `/ask?q=…` | Asks `q` at once (once Clerk has loaded) as a new conversation |
| `/ask?packed=…` | The same, for a long Query |
| `/ask/{id}` | Loads that conversation and scrolls to its latest question |
| First answer | The `conversation` event gives the id; `replaceState` to `/ask/{id}`, **without** remounting, so a reload shows the conversation and asks nothing |
| "New question", or the "Ask a question" link | `pushState` to `/ask` (or, already there, starts it afresh); focus goes to the box |
| Coming back to `/ask` after another page | Starts afresh |
| A Query finds the conversation gone (404) | It carries on as a new question at `/ask` |
| Click in the sidebar | `pushState` to `/ask/{id}`; an answer still being written is cancelled |
| The open conversation is deleted | `replaceState` to `/ask`, an empty new question |
| A different user signs in | Nothing of the last user's conversation or list stays |

### The sidebar

`Sidebar` and `ConversationList`: "New question", then the user's Law conversations, the latest asked in first, as a drawer under 64rem. `useLawConversations` (`ask/law-conversations.ts`) holds the list. A saved answer or a deletion changes it at once and then loads it again, so an answer to an earlier load cannot undo the change. If it cannot be loaded, the sidebar says so and offers Try again; asking still works.

### Where a Query comes from

- The question box (Enter sends, Shift+Enter adds a line). It stops at 2,000 characters and counts down for the last 200.
- The landing page's `AskBox`, example links and specimen, which navigate to `/ask?q=…` (`askHref`). `AskBox` stops at 2,000 characters and counts down in the same way.
- "Ask LegalLens about this Provision" on a `/law` page (`askAboutProvision`).
- A suggested question on a refusal ("Ask this instead"), which is asked in the same conversation.

**Long Queries.** A Hindi letter takes nine characters in an address, so 2,000 of them came to about 18,000, which servers refuse: Vercel takes 14 KB, and Node 16 KB with all the headers. When the address would pass 2,000 characters, `askHref` (`lib/corpus.ts`) writes `?packed=` instead: two bytes a letter in base64url, at most about 5,350 characters for the longest Query. `queryOf` reads both forms. One that cannot be decoded opens an empty new question; one cut short asks what is left, as `?q=` does.

A new Query aborts one still being answered, and so does leaving; the backend then saves nothing. A `?q=` Query interrupted by leaving starts again on return.

### Deleting a conversation

`ConfirmDelete` first only asks; "Yes, delete" sends the `DELETE`. A conversation already gone counts as deleted. Escape cancels, and focus is moved deliberately at every step.

### Errors and limits

`lib/law-conversation-requests.ts` names each outcome, and its `failureMessage` words those that read the same everywhere. `sessionMessage` in `chat/sign-in-again.tsx` words a refused token. A Query that failed is told so in its own language. This is what a reader who asked sees:

| Outcome | What happened | What the reader sees | Action offered |
|---|---|---|---|
| `unreachable` | `fetch` threw, no body, or the stream stopped before the answer | Could not reach the service | Try again |
| `session` | 401 that no fresh token could cure, and Clerk says signed out | Session expired, sign in again to ask your question | Sign in again (a modal that returns to this conversation or Query) |
| `session` | 401 that no fresh token could cure, but still signed in | Could not confirm your sign-in | Try again |
| `busy` | 429 with `Retry-After` over 60 seconds | Try again in "5 hours 30 minutes" (`waitText`, rounded up) | Try again |
| `busy` | 429 otherwise | Wait a minute | Try again |
| `unavailable` | 5xx, or an `error` event | Service unavailable; the running Stage is marked failed | Try again |
| `gone` | 404 with a conversation id | The conversation was not found | Try again, which starts a new one |
| `invalid` | 422 | The question could not be processed | Try again |
| `other` | Any other status | Something went wrong | Try again |
| `aborted` | A new Query, or leaving the page | Nothing | |

`/ask` is limited by the backend's per-user rate limit (per minute and per rolling 24 hours). See [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md). The browser can only read `Retry-After` because the backend lists it in CORS `expose_headers`.

---

## 7. Rendering an answer

`Answer` and `Refusal` (`app/answer-view.tsx`) draw what came back. `readAnswer` (`lib/answer-reading.ts`) first works out an answer's paragraphs, the sources each one rests on, their numbers and the order of the lists. The screen and the copied text both present that one reading, so they cannot disagree.

### Order on screen

1. Trust label (`Stamp`), how many Provisions were found in the statute text, and an explanation for the weaker labels. The count claims no more than the Citation check does, that each Provision is there, and leaves checking the answer to the reader.
2. The answer text, with `lang` set from `answer_language`. Each paragraph is a Point, and ends with its Markers. An answer without Points is split into paragraphs on blank lines instead.
3. The disclaimer, a "Sources: 2 Citations" button, which also says how many are repealed, and "Copy answer".

### The language around an answer

What LegalLens says around an answer is in the answer's language: the Trust label and its explanation, the disclaimer, the sources panel with its repealed and model Act warnings, a refusal, the copied text and what a screen reader is told. Stages and failures come before there is an answer, so they are in the Query's language (`detectedLang`).

- **The words** are in `lib/answer-words.tsx`, one entry in English and one in Hindi for each message. Both have the same type, so a message added in one language alone does not compile. The Hindi uses the backend's terms.
- **Still English:** the header, the sidebar, the empty screen, the question box, `/law` and the landing page. So are the names of Acts, chapters and the law itself, which are marked `lang="en"` (inside a Hindi `aria-label`, such as a Marker's, they cannot be); the panel says in Hindi that the law is in English.

### The sources panel

An answer's sources are not in the answer. `SourcesPanel` shows them, Citations first, then web sources (title and site name). In each group the numbered sources come first, in order, then those no Point names. An only Citation has its text open from the start.

- **Where.** From `xl` (80rem) it is a column to the right of the messages and the question box, sized so that the answer's lines do not wrap afresh. Below that it stands under the messages in the question box's place, no taller than 58% of the space (80% in a window under 32rem high), so the claim and its source are both in view. It is one element placed by CSS, so resizing the window keeps it.
- **One at a time.** `Conversation` holds which answer's sources are open, which source was asked for, and what was pressed. Every answer counts its sources from 1, so the panel names the Query when the conversation has several.
- **Opening it.** A Marker, a Provision mention and the "Sources" button all call `onSources`. `keepInView` then scrolls the conversation just far enough to show the paragraph that was pressed.
- **Closing it.** "Close" and Escape return focus to what was pressed, and scroll back to it if the conversation has moved. The "Sources" button closes it too, and so does asking the next Query.
- **Coming back.** Next keeps the page when the reader follows a link to `/law`. The panel moves the focus and the scroll once per press, so it does not do so again when the page is shown again.

### The reveal

A fresh answer fades in word by word (`useReveal`), about one word every 30 ms, and faster for a long answer so that it finishes within 2 seconds. Words split only on whitespace, so Hindi graphemes stay whole, and the full text is in the DOM from the start. The sources, the Markers and the links appear once it has "settled". Clicking the text (unless selecting it) or pressing Escape skips the reveal. `Answer` is wrapped in `memo`, so typing the next Query does not draw every answer above it again; what `Conversation` passes to it has to stay the same between renders for that to hold. It is off for answers already read (`instant`) and under `prefers-reduced-motion`.

### Markers

A Marker is the small outlined number at the end of a Point that leads to one of its sources. It means the model says the Point rests on that source, not that the source proves it. `readAnswer` gives out the numbers and `app/marker.tsx` draws them.

- **One series.** Numbers count from 1 in order of first appearance, across Provisions and web sources. A source keeps its number throughout the answer. Hindi answers use the same digits.
- **Order within a Point.** Its Provisions come first, then its web sources. A Point that names an earlier source again can therefore end with 2 before 1.
- **Colour.** Violet means checked against the Corpus, so only a Provision's Marker is violet. A web source's is in ink.
- **Pressing one** opens the sources panel at that source and moves focus there. The focus outline shows only for a keyboard; after a mouse press the filled number marks the source. A Provision's card is opened first. A web source's Marker leads to its link in the panel, not to the site.
- **The source being read** has its number filled in, on every Marker that leads to it and beside the source.
- **Wrapping.** A word joiner holds the first Marker to the Point's last word. The rest may wrap, so a long run fits a phone.
- **Screen readers** hear "Source 2:" and the source's name. The number beside the source itself is hidden from them.

A source no Point names has no number: a Superseding provision LegalLens added, or a web source that was found but not used. Refusals and "cannot answer" messages have no `points`, and nor do answers saved before Points were recorded, so they show no Markers. A source that a Point names but that is not on the answer's lists gets no number either, so no Marker leads nowhere.

### Linking Provision mentions to Citation cards

Markers come from the Points. The links on Provision names inside the text do not: the frontend finds those mentions itself. `readMentions` (`lib/answer-reading.ts`) does it for a whole answer, paragraph by paragraph, with `lib/mentions.ts`:

1. `splitMentions` runs three regular expressions: Act then number ("IPC 302", "BNS section 103", "भारतीय न्याय संहिता की धारा 103", "Indian Contract Act, Section 74"), number then Act ("section 103 of the BNS", "धारा 103 BNS"), and Articles ("Article 21", "अनुच्छेद 21", always the Constitution).
2. **Only Provisions in this answer's own Citation list match** (plus the repealed ones those Citations point back to), so every chip has somewhere to go and nothing unverified is turned into a link. The number is compared without regard to letter case, and the card's own spelling is used.
3. Overlaps are resolved by keeping the earlier, longer match.

The Acts and their aliases are in `lib/act-names.json`, a copy of `ACT_ALIASES` in `backend/src/legallens/law/refs.py`: the two apps are deployed apart. A backend test (`tests/law/test_frontend_names.py`) fails when they differ. The landing page lists the Acts behind "See all" in the file's order, the repealed ones last; `/law` has the backend's alphabetical order.

Each match is drawn as:

- **An in-force or model Provision:** a violet chip (a `span` with `role="button"`, because a real button cannot wrap across lines).
- **A repealed Provision:** struck through in red. The first time the answer names it, a note in the answer's language follows with the replacement ("repealed, now BNS 103"). `repealedProvisions` builds this from `superseded_by` on repealed Citations and `supersedes` on in-force ones. A repealed Provision that is not itself cited is struck through but not clickable.

Pressing a chip opens the sources panel with that card open, at the top and focused. Card ids come from `cardId(citation)`; one answer's sources are on the page at a time, so a Provision never has two cards.

`CitationCard` shows its number if a Point names it, the Provision's name, chapter and Status, its warnings, a link to `/law`, and the verbatim text on demand. `provisionText` (`lib/provision-text.ts`) joins the line breaks that only came from the printed page and keeps those that start a sub-section, proviso, Explanation or Illustration. It changes no words.

The notices in `provision-notes.tsx` give the repeal date, on cards and on `/law` pages: "This Provision was repealed on 1 July 2024", and "Replaces …, repealed on 1 July 2024" on the Provision that took its place. `repealDate` (`lib/repeal-date.ts`) knows it for the Indian Penal Code, the Code of Criminal Procedure and the Indian Evidence Act only. Any other repealed Provision, such as an omitted Article of the Constitution, "has been repealed", with no date. A Provision with a `note` (part of it is not in force or has no effect yet, a later Act, rule or order changes its effect, or a court has struck part of it down) shows it too, under "Note" or "टिप्पणी", and the copied text carries it.

### Copy answer

`answerAsText` (`lib/answer-text.ts`) builds plain text, its headings and notes in the answer's language: the question, Trust label, answer, each Citation in full with a link to this site's `/law` page, web sources and the disclaimer. Each Point ends with its numbers, as `[1]`, and the lists carry the same numbers; a source no Point names has a dash. A repealed Citation is flagged with the date, if known, and what replaced it, and a model Act one as not in force by itself. The outcome is announced as "Copied" or "Could not copy".

### Refusals

`Refusal` shows the reason and, if there is one, a suggested question. On `/ask` one press asks it, in the same conversation.

---

## 8. The law browser (`/law`)

```
page → params (inside Suspense) → getActs / getAct / getProvision  ("use cache: remote")
                                    → backend → view component
                                    → null → notFound()
                                    → thrown → law/error.tsx
```

`lib/law-api.ts` holds three cached functions. Each starts with `"use cache: remote"` and `cacheLife("hours")`, which in this version of Next means:

| Setting | Value | Meaning |
|---|---|---|
| `stale` | 5 minutes | The browser may reuse what it has without asking |
| `revalidate` | 1 hour | After this the entry is refreshed in the background |
| `expire` | 1 day | After this with no requests, the next one waits for fresh data |

The cache key includes the function and its arguments, so each Act and Provision has its own entry.

- **Not found is a result.** A 404 becomes `null`, is cached like any other value, and the page calls `notFound()` (`law/not-found.tsx`, "Not in the Corpus").
- **Failures are thrown,** so they are not cached. `law/error.tsx` explains that the service may be waking up and offers Try again. Each read times out after 15 seconds.
- **The backend is never read during the build:** the `/law` page calls `connection()` first, and the other two depend on route params. `generateStaticParams` must name at least one Act, so the Act page names one that does not exist (`__placeholder__`) and answers it with `notFound()`.
- **The cache is the host's shared one.** On Vercel, `"use cache: remote"` stores entries in its [Runtime Cache](https://vercel.com/docs/runtime-cache), which every server instance in a region reads. A plain `"use cache"` is held in memory, which on serverless hosting rarely lasts from one request to the next. Under `next start` both are in memory.
- **An Act's page is also stored whole** (see section 2), so a repeat visit is served from the edge without running the page. It follows the same `cacheLife`: refreshed in the background after an hour, and streamed again on the first visit after a day with none. If a refresh fails, the old page stays. A page that failed to load is not stored.
- **Hosting it other than on Vercel:** Vercel makes the browser check before it reuses a stored page. `next start` sends `s-maxage` with `stale-while-revalidate`, so after a deploy a browser can mix the old build with the new, and a click can change the address but not the page (seen locally). Send `max-age=0, must-revalidate` instead.
- **`ActView` is a Client Component** so that the page carries the list once as data. Rendered on the server only, the markup of every row was sent twice, and the Constitution has about 500. It takes `lawHref` from `lib/law-href.ts`, not `lib/corpus.ts`, to keep the rest of that file out of the browser.
- After a Corpus release, old text can be served for up to a day, and so can "Not in the Corpus" for an Act that is new. For an Act's page it can be nearly two, as the page can be stored from a day-old entry. Redeploying the frontend once the backend is live starts both caches empty (on Next 16.4; from 16.5 data entries can outlive a deploy, so purge the Runtime Cache in Vercel as well).

The views: `ActsView` strikes through repealed Acts and names the replacement (`REPLACED_BY`); `ActView` groups consecutive Provisions by chapter, showing each one's first line; `ProvisionView` shows the full text, Status warnings, links to superseding or superseded Provisions and "Ask LegalLens about this Provision". Act names and numbers go into addresses URL-encoded (`lawHref`) and are decoded by `decodeParam`.

---

## 9. Clerk in the browser

| Where | What it does |
|---|---|
| `app/layout.tsx` | `<ClerkProvider>` around the whole app, with the sign-in addresses, look and words |
| `clerk-look.ts` | Clerk's sign-in and sign-up forms in the theme's colours and type, on their pages and in the modal. The user menu keeps Clerk's look |
| `/sign-in`, `/sign-up` | Clerk's `<SignIn>` and `<SignUp>`, which run every step: password, email code, Google, reset |
| `proxy.ts` | Server-side `auth.protect()` for `/ask` |
| `AccountNav` | Nothing until Clerk loads (no "Sign in" flash), then `SignInButton` or `UserButton` |
| Screens | `useAuth()` for `getToken`, `isLoaded`, `isSignedIn`, `userId` |
| `SignInAgain` | A **modal** sign-in with a forced return address, so the reader comes back to the same conversation or Query |
| `sessionMessage` | Words a 401 differently when Clerk says signed out than when it still has a session |

The app never stores a token. It asks Clerk each time, and Clerk returns a cached one or a fresh one if it is about to expire. How the backend verifies it is in [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md). Whatever cookies or storage the Clerk SDK itself uses are managed by Clerk and not by this code.

---

## 10. Everything kept on the client

| Where | What | Written | Cleared |
|---|---|---|---|
| `localStorage["theme"]` | `"light"` or `"dark"` | When the theme toggle is pressed | Never by the app |
| React state in kept pages | A Query being typed, loaded conversations, the sources panel and its opened cards | | On reload, or when Next drops the page |
| History state and the address | The open conversation id; `/ask?q=<Query>` | Navigation | Browser history |

No Query or answer is written to `localStorage` or `sessionStorage` by the app. A link that carries a Query (`/ask?q=…`, or `/ask?packed=…`, which is shorter but hides nothing) puts it in browser history until the address is replaced, and sends it to the Next.js server with the page request. The wider privacy picture is in [DATA_FLOW.md](DATA_FLOW.md).

---

## 11. Styling and theming

Colours are CSS variables on `:root` in `app/globals.css`, exposed to Tailwind with `@theme inline` (`bg-paper`, `text-ink`, `text-stamp` and so on). The same file defines the `mouse:` variant, the `measure` utility, the Trust stamp variants, the Stage and reveal animations and their reduced-motion overrides. What the colours and fonts mean is in [DESIGN.md](../../DESIGN.md).

Theme selection:

1. With no choice saved, a `prefers-color-scheme` media query follows the device.
2. The toggle sets `data-theme` on `<html>`, which overrides the media query, and saves it.
3. An inline script in `<head>` applies a saved choice before first paint, so there is no flash (`suppressHydrationWarning` on `<html>` allows the difference from the server's HTML).
4. `ThemeToggle` reads the current theme with `useSyncExternalStore`, watching the attribute and the media query. The server renders it as light.

Fonts are loaded with `next/font` as CSS variables: Anek for the interface, Tiro for law and quotations, both covering Devanagari. Only Anek Latin has the width axis that condensed headings use. Anek Devanagari is not preloaded, so a page without Hindi in the interface, such as those under `/law`, does not fetch it. Tiro preloads only its Latin files, and its Hindi ones are fetched when Hindi is first shown in it, as in a Hindi answer.

---

## 12. Testing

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
| `app/ask/ask-view.test.tsx` | `?q=` links, streaming and Stages, errors, cancellation, user changes, keyboard, scroll and focus, reveal, Markers, mentions, copy, repealed notes |
| `app/ask/conversations.test.tsx` | Saved conversations and their addresses, switching, deleting, the drawer |
| `app/law/law-views.test.tsx` | The three view components |
| `app/landing-page.test.tsx`, `app/account-nav.test.tsx` | Landing page, sign-in states |
| `app/sign-in-frame.test.tsx` | Article 14 beside the form, and the Query a visitor had asked |
| `app/ask-link.test.tsx` | Which links are prefetched, by sign-in state |
| `app/answer-view.test.tsx` | Answers already read are not drawn again or timed |
| `proxy.test.ts`, `lib/protected-routes.test.ts` | Which paths need sign-in |
| `lib/law-conversation-requests.test.ts` | Tokens, status codes, the answer stream, aborted requests |
| `lib/answer-reading.test.ts` (an answer's Points, source numbers and first mentions), `answer-text.test.ts`, `corpus.test.ts` (addresses that carry a Query), `mentions.test.ts`, `provision-text.test.ts`, `provision-names.test.ts` | Pure functions |

Two helpers support the chat tests: `chat/fake-address.ts` (a `usePathname` and `useSearchParams` that follow `history` writes) and `ask/fake-backend.ts` (an in-memory `/ask` API with hand-driven SSE streams).

`lib/sse.ts` and `lib/retry-after.ts` have no test files of their own; the screen tests exercise them. `lib/law-api.ts` (the caching) has no test, and the repository has no browser end-to-end suite or CI workflow.

---

## 13. Running it and environment variables

```bash
cd frontend && npm install && npm run dev   # http://localhost:3000
```

Put these in `frontend/.env.local` (git-ignored):

| Variable | Read by | Notes |
|---|---|---|
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Clerk, browser and server | Your instance's publishable key |
| `CLERK_SECRET_KEY` | Clerk on the Next server | Secret |
| `NEXT_PUBLIC_API_URL` | `lib/api-url.ts` and `lib/law-api.ts` | Default `http://localhost:8000`. Defined separately in both files |

`NEXT_PUBLIC_` values are fixed at build time, so changing one needs a rebuild. The backend must list the site's origin in `CORS_ORIGINS` and `CLERK_AUTHORIZED_PARTIES` (both default to `http://localhost:3000`). The live site is deployed on Vercel with root directory `frontend` (see `README.md` and `scripts/deploy-wizard.sh`).

---

## 14. Limitations and surprising behaviour

- **A lost connection after the answer is saved is not noticed.** Try again asks a second time, which can leave a duplicate turn or a second conversation that appears after a reload.
- **A link to `/ask?q=…` sends the Query as soon as it opens,** which counts against the rate limit.
- **Mention linking is pattern matching.** A number must sit next to the Act name or section word. "BNS की धारा 103" is not linked, nor is the second number in "BNS 101 and 103".
- **A `/law` Provision page runs the text together.** `ProvisionView` prints the stored text without preserving line breaks (a test asks for this, because the source breaks fall mid-sentence), while a Citation card uses `provisionText` to keep sub-sections apart.
- **All `/law` pages share one tab title.**
- **The drawer's backdrop ignores the theme toggle.** `sidebar.tsx` uses Tailwind's `dark:` variant, which by default follows the device, and `globals.css` does not redefine it for `data-theme`. With a theme that differs from the device's, the backdrop colour is wrong.
- **Once a theme is chosen,** the interface offers no way to go back to following the device.
- `frontend/README.md` is still the `create-next-app` template (it mentions a font the app does not use), and the SVGs in `frontend/public/` are not referenced by the source.

---

## 15. File map

```
frontend/
├─ next.config.ts          cacheComponents, partialPrefetching, Tailwind loader
├─ vitest.config.ts        jsdom, globals, @ alias
├─ vitest.setup.ts         Clerk and matchMedia mocks
├─ eslint.config.mjs · tsconfig.json · package.json · AGENTS.md
└─ src/
   ├─ proxy.ts                    sign-in check for /ask
   ├─ lib/
   │  ├─ api-url.ts               backend address (browser)
   │  ├─ sse.ts                   readEvents
   │  ├─ law-conversation-requests.ts   every browser call: tokens, outcomes, the answer stream
   │  ├─ ask-stream.ts            detectedLang
   │  ├─ retry-after.ts           Retry-After, how long to wait in words
   │  ├─ modified-click.ts        a click meant for a new tab
   │  ├─ ask-types.ts             /ask and law response shapes
   │  ├─ conversation-types.ts    saved conversation shapes
   │  ├─ law-api.ts               cached server reads of the law
   │  ├─ act-names.json           each Act and its aliases, checked against the backend
   │  ├─ provision-names.ts       how a Provision is named, parse "<Act> <number>" references
   │  ├─ corpus.ts                the list of Acts, example Queries, address helpers
   │  ├─ law-href.ts              the address of an Act or Provision page
   │  ├─ repeal-date.ts           when the three old criminal codes were repealed
   │  ├─ answer-reading.ts        an answer's paragraphs, sources and their numbers
   │  ├─ mentions.ts              Provision mentions in answer text
   │  ├─ provision-text.ts        tidy a Provision's line breaks
   │  ├─ answer-text.ts           copy as text, disclaimer
   │  ├─ answer-words.tsx         what is said around an answer, in English and Hindi
   │  ├─ trust-labels.ts          the Trust labels' English wording
   │  ├─ reduced-motion.ts        whether the reader asked for less motion
   │  └─ protected-routes.ts      needsSignIn, the sign-in addresses
   └─ app/
      ├─ layout.tsx · globals.css · favicon.ico
      ├─ page.tsx · landing-page.tsx
      ├─ site-header.tsx · account-nav.tsx · theme-toggle.tsx
      ├─ clerk-look.ts · sign-in-frame.tsx · asked-query.tsx
      ├─ sign-in/[[...sign-in]]/page.tsx · sign-up/[[...sign-up]]/page.tsx
      ├─ ask-box.tsx · stage-list.tsx · stamp.tsx
      ├─ answer-view.tsx · marker.tsx · sources-panel.tsx · citation-card.tsx · provision-notes.tsx
      ├─ ask/
      │  ├─ layout.tsx · page.tsx · [id]/page.tsx
      │  ├─ ask-view.tsx · conversation.tsx
      │  ├─ address.ts · law-conversations.ts
      │  └─ fake-backend.ts                           (test helper)
      ├─ chat/
      │  ├─ question-box.tsx
      │  ├─ sidebar.tsx · conversation-list.tsx
      │  ├─ confirm-delete.tsx · sign-in-again.tsx
      │  └─ fake-address.ts                           (test helper)
      └─ law/
         ├─ layout.tsx · page.tsx · acts-view.tsx
         ├─ [act]/page.tsx · act-view.tsx
         ├─ [act]/[number]/page.tsx · provision-view.tsx
         └─ loading-note.tsx · error.tsx · not-found.tsx
```
