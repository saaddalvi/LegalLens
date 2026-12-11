"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useEffectEvent, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Answer, prefersReducedMotion, Refusal } from "../answer-view";
import { BUTTON_CLASS } from "../ask-box";
import SignInAgain, { sessionMessage } from "../contracts/sign-in-again";
import type { Stage } from "../stage-list";
import StageList from "../stage-list";
import { API_URL } from "@/lib/api-url";
import type { AskResponse } from "@/lib/ask-types";
import { detectedLang, errorMessage } from "@/lib/ask-stream";
import type { ConversationRef, ConversationTurn } from "@/lib/conversation-types";
import { readEvents } from "@/lib/sse";
import QuestionBox from "./question-box";

const MISSING = "We could not find that conversation. It may have been deleted.";

// `fresh` marks an answer that arrived while this page was open, which is revealed word by word;
// one loaded with the page is shown at once. `key` stays with a Query from being asked to being
// answered, whatever happens to the turns before it, so its question is never drawn afresh.
// `seen` marks one that was on the page when the page was left.
type Shown = ConversationTurn & { key: string; fresh: boolean; seen?: boolean };
type Pending = {
  key: string;
  q: string;
  stages: Stage[];
  error: string | null;
  // The Stage that was running when answering failed, when there was one.
  failedStage: string | null;
  // The service refused the session token: where signing in again comes back to.
  unauthorized?: { returnTo?: string };
};

const waiting = (key: string, q: string): Pending => ({ key, q, stages: [], error: null, failedStage: null });

// One Query and what came of it: the question in a bubble on the right, the reply on the left.
// A `live` turn, asked while this page was open, is given at least the height of the
// conversation's window while it is the latest, so that its question can be scrolled to the top.
function Turn({
  query,
  questionRef,
  latest,
  live,
  children,
}: {
  query: string;
  questionRef: React.RefObject<HTMLParagraphElement | null>;
  latest: boolean;
  live: boolean;
  children: React.ReactNode;
}) {
  return (
    <li
      data-place="the answer"
      className={`flex flex-col gap-5 ${latest && live ? "min-h-[calc(100cqh-1.5rem)]" : ""}`}
    >
      <p
        ref={latest ? questionRef : undefined}
        tabIndex={-1}
        lang={detectedLang(query)}
        className="max-w-[85%] scroll-mt-4 self-end whitespace-pre-wrap break-words rounded-3xl rounded-br-md bg-ledger px-4 py-2.5"
      >
        <span className="sr-only">You asked: </span>
        {query}
      </p>
      {children}
    </li>
  );
}

// The scrolling window onto the conversation, with its column of messages.
function Messages({ scroller, children }: { scroller?: React.Ref<HTMLDivElement>; children: React.ReactNode }) {
  return (
    <div ref={scroller} className="scroll-area @container-size relative min-h-0 flex-1">
      <div className="mx-auto flex min-h-full w-full max-w-2xl flex-col px-4 py-6">{children}</div>
    </div>
  );
}

// What an empty conversation can do: ask a Query itself, or send the reader to the box.
type Actions = { ask: (q: string) => void; focusBox: () => void };

// Draws a page's empty state. A component of its own, so that the actions reach it as props:
// they use refs, which may not be handed to a function called while rendering.
function Empty({ render, ...actions }: Actions & { render: (actions: Actions) => React.ReactNode }) {
  return render(actions);
}

// The saved Queries and answers of one conversation, and the box for the next Query. Without a
// conversationId the first Query to be answered starts one. Each Query streams its Stages; a new
// Query cancels one still being answered, and so does leaving.
export default function Conversation({
  conversationId,
  initialQuery,
  focusBoxOnArrival = false,
  asksSuggestion = false,
  maxLength,
  noSourceNotice,
  signInReturnTo,
  askPath,
  turnsPath,
  questionLabel,
  empty,
  refusedMessage,
  onSaved,
  onMissing,
  onGone,
  onStartNew,
}: {
  // Read once, on arrival: a conversation that gets its id here is not loaded again.
  conversationId?: string;
  // A Query to ask on arrival, once Clerk can say who is asking. Read once.
  initialQuery?: string;
  focusBoxOnArrival?: boolean;
  // Whether pressing the question a refusal suggests asks it; otherwise it is put in the box.
  asksSuggestion?: boolean;
  // The longest Query the box takes.
  maxLength?: number;
  // What a screen reader is told of a reply that found no source, if not that it is ready.
  noSourceNotice?: string;
  // Offers signing in again once the session has ended, and says where that comes back to.
  signInReturnTo?: (conversationId: string | undefined, query: string | undefined) => string;
  // Where a Query is sent, under the API's address.
  askPath: string;
  // Where a saved conversation's turns are read from, under the API's address.
  turnsPath: (conversationId: string) => string;
  // The accessible name of the question box.
  questionLabel: string;
  // What is shown while the conversation is empty.
  empty: (actions: Actions) => React.ReactNode;
  // What to say when the service turns a Query down.
  refusedMessage: (res: Response) => string;
  // A Query was answered and saved to this conversation.
  onSaved: (conversation: ConversationRef) => void;
  // The conversation to be loaded is no longer there.
  onMissing: (conversationId: string) => void;
  // A Query found this conversation gone; it carries on as a new one.
  onGone: (conversationId: string) => void;
  onStartNew: () => void;
}) {
  const { getToken, isLoaded, isSignedIn } = useAuth();
  // null while a saved conversation's turns are on their way.
  const [turns, setTurns] = useState<Shown[] | null>(() => (conversationId ? null : []));
  // Why the turns could not be loaded. status is null when the service was not reached.
  const [loadError, setLoadError] = useState<{ status: number | null } | null>(null);
  const [loads, setLoads] = useState(0); // counts up on each "Try again"
  const [pending, setPending] = useState<Pending | null>(() =>
    initialQuery ? waiting("asked-first", initialQuery) : null,
  );
  // The Query to ask on arrival, until it has been answered, has failed or has been replaced.
  const unasked = useRef(initialQuery);
  const [query, setQuery] = useState("");
  const running = useRef<AbortController | null>(null);
  const conversationIdRef = useRef(conversationId); // set by the backend once one is started
  const latestQuestion = useRef<HTMLParagraphElement>(null);
  const asked = useRef(0); // numbers the Queries asked on this page, for their keys
  const form = useRef<HTMLFormElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const opened = useRef(false); // whether a loaded conversation has been moved to its latest turn
  // Tells a screen reader that the reply has arrived, as the Stages that were being read go.
  const [notice, setNotice] = useState("");

  // Leaving, for another conversation or another page, cancels an answer still being written.
  // Next may keep the page left and show it again, so its half-done Stages go too, and an
  // answer already seen is not revealed afresh.
  useLayoutEffect(
    () => () => {
      running.current?.abort();
      setPending((p) => (p && p.error === null ? null : p));
      setTurns((t) => t && t.map((turn) => ({ ...turn, seen: true })));
    },
    [],
  );

  const unloaded = turns === null;
  const missing = useEffectEvent(onMissing);
  const pathOf = useEffectEvent(turnsPath);
  useEffect(() => {
    const saved = conversationIdRef.current;
    if (!unloaded || !saved) return;
    const controller = new AbortController();
    (async () => {
      try {
        const token = await getToken();
        const res = await fetch(`${API_URL}${pathOf(saved)}`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          signal: controller.signal,
        });
        if (controller.signal.aborted) return;
        if (res.status === 404) missing(saved);
        if (!res.ok) return setLoadError({ status: res.status });
        const loaded = (await res.json()) as ConversationTurn[];
        setTurns(loaded.map((t, i) => ({ ...t, key: `saved-${i}`, fresh: false })));
        setLoadError(null);
      } catch {
        if (!controller.signal.aborted) setLoadError({ status: null });
      }
    })();
    return () => controller.abort();
  }, [unloaded, loads, getToken]);

  // A saved conversation opens on its latest question, as it was left. Only its own window
  // moves, and only once.
  useLayoutEffect(() => {
    const view = scroller.current;
    const question = latestQuestion.current;
    if (opened.current || !conversationId || !view || !question) return;
    opened.current = true;
    view.scrollTop = question.offsetTop - 16;
  }, [conversationId, turns]);

  async function ask(q: string) {
    if (q !== unasked.current) unasked.current = undefined;
    running.current?.abort(); // a new Query cancels the one in flight
    const controller = new AbortController();
    running.current = controller;
    const current = () => !controller.signal.aborted;
    // A Query tried again keeps the key it failed under.
    const key = pending?.error && pending.q === q ? pending.key : `asked-${++asked.current}`;
    // On the page before it is scrolled to.
    flushSync(() => {
      setPending(waiting(key, q));
      setNotice("");
    });
    // A starter or "Try again" leaves the page as it is pressed, taking the focus with it.
    if (document.activeElement === document.body) latestQuestion.current?.focus({ preventScroll: true });
    latestQuestion.current?.scrollIntoView?.({
      behavior: prefersReducedMotion() ? "auto" : "smooth",
      block: "start",
    });
    let latest: string | null = null; // the latest Stage to start
    const fail = (message: string, unauthorized?: Pending["unauthorized"]) => {
      if (!current()) return;
      unasked.current = undefined;
      setPending((p) => p && { ...p, error: message, failedStage: latest, unauthorized });
    };
    try {
      // Clerk hands back a fresh token when the cached one is about to expire.
      const token = await getToken();
      const res = await fetch(`${API_URL}${askPath}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ query: q, conversation_id: conversationIdRef.current }),
        signal: controller.signal,
      });
      if (res.status === 404 && conversationIdRef.current) {
        // Deleted elsewhere, perhaps with what it was about: the next try starts a new one, and
        // is told if that has gone too.
        onGone(conversationIdRef.current);
        conversationIdRef.current = undefined;
        setTurns([]);
        return fail(`${MISSING} Try again to start a new one.`);
      }
      if (!res.ok)
        return fail(
          refusedMessage(res),
          res.status === 401 ? { returnTo: signInReturnTo?.(conversationIdRef.current, q) } : undefined,
        );
      if (!res.body) return fail(errorMessage(null));
      let finished = false;
      await readEvents(res.body, (name, data) => {
        if (!current()) return;
        if (name === "stage") {
          latest = (data as Stage).id;
          setPending((p) => p && { ...p, stages: [...p.stages, data as Stage] });
        } else if (name === "conversation") {
          conversationIdRef.current = (data as ConversationRef).id;
          onSaved(data as ConversationRef);
        } else if (name === "answer") {
          finished = true;
          answered({ key, query: q, response: data as AskResponse, fresh: true });
        } else if (name === "error") {
          finished = true;
          fail(errorMessage(503));
        }
      });
      if (!finished) fail(errorMessage(null));
    } catch {
      fail(errorMessage(null));
    }
  }

  function answered(turn: Shown) {
    unasked.current = undefined;
    flushSync(() => {
      setTurns((t) => [...(t ?? []), turn]);
      setPending(null);
      setNotice(
        turn.response.response_type === "refusal"
          ? "LegalLens could not answer that question."
          : noSourceNotice && turn.response.trust_label === "none"
            ? noSourceNotice
            : "Your answer is ready.",
      );
    });
    // Focus comes back to the box for the next Query, unless the reader has moved elsewhere.
    const focused = document.activeElement;
    if (focused === document.body || focused === latestQuestion.current || form.current?.contains(focused))
      box.current?.focus({ preventScroll: true });
  }

  // A question offered by a refusal is asked at once, or put in the box ready to be sent.
  function reformulate(q: string) {
    if (asksSuggestion) {
      void ask(q);
      // The button pressed stays with the refusal, so focus moves on to the new question.
      latestQuestion.current?.focus({ preventScroll: true });
      return;
    }
    setQuery(q);
    box.current?.focus({ preventScroll: true });
  }

  function send() {
    const q = query.trim();
    if (!q) return;
    setQuery("");
    void ask(q);
  }

  const askOnArrival = useEffectEvent((q: string) => void ask(q));
  useEffect(() => {
    const q = unasked.current;
    if (!q || !isLoaded) return;
    // After the effects, as asking updates the page at once.
    const soon = setTimeout(() => askOnArrival(q));
    return () => clearTimeout(soon);
  }, [isLoaded]);

  useEffect(() => {
    if (focusBoxOnArrival) box.current?.focus({ preventScroll: true });
  }, [focusBoxOnArrival]);

  const loading = pending !== null && pending.error === null;
  // The session has ended, so only signing in again can help.
  const signedOut = signInReturnTo !== undefined && isSignedIn === false;
  if (loadError) {
    const gone = loadError.status === 404;
    function retry() {
      setLoadError(null);
      setLoads((n) => n + 1);
    }
    return (
      <Messages>
        <div role="alert" className="flex flex-col items-start gap-3 border-l-2 border-redtape pl-4">
          <p className="text-redtape">
            {gone
              ? MISSING
              : loadError.status === 401 && signInReturnTo
                ? sessionMessage(isSignedIn, "read this conversation")
                : errorMessage(loadError.status)}
          </p>
          {loadError.status === 401 && signedOut ? (
            <SignInAgain returnTo={signInReturnTo(conversationId, undefined)} />
          ) : (
            <button type="button" onClick={gone ? onStartNew : retry} className={BUTTON_CLASS}>
              {gone ? "Start a new conversation" : "Try again"}
            </button>
          )}
        </div>
      </Messages>
    );
  }
  if (turns === null)
    return (
      <Messages>
        <p className="text-muted">Loading…</p>
      </Messages>
    );
  return (
    <>
      <Messages scroller={scroller}>
      {turns.length === 0 && !pending && (
        <Empty render={empty} ask={(q) => void ask(q)} focusBox={() => box.current?.focus()} />
      )}

      {(turns.length > 0 || pending) && (
        <ol className="flex flex-col gap-10">
          {/* One list, so a question keeps its place in the page when its answer arrives. */}
          {[
            ...turns.map((t, i) => (
              <Turn key={t.key} query={t.query} questionRef={latestQuestion} latest={!pending && i === turns.length - 1} live={t.fresh}>
                {t.response.response_type === "refusal" ? (
                  <Refusal
                    result={t.response}
                    query={t.query}
                    onSuggestion={reformulate}
                    asksSuggestion={asksSuggestion}
                    instant={!t.fresh || t.seen}
                    level={3}
                  />
                ) : (
                  <Answer result={t.response} query={t.query} instant={!t.fresh || t.seen} scope={`turn-${i}-`} level={3} foldSources />
                )}
              </Turn>
            )),
            pending && (
              <Turn key={pending.key} query={pending.q} questionRef={latestQuestion} latest live>
                {(loading || pending.stages.length > 0) && (
                  <StageList
                    stages={pending.stages}
                    loading={loading}
                    failedStage={pending.failedStage}
                    lang={detectedLang(pending.q)}
                  />
                )}
                {pending.error && (
                  <div role="alert" className="flex flex-col items-start gap-3 border-l-2 border-redtape pl-4">
                    <p className="text-redtape">
                      {/* A refused token ends a session, or is a passing fault while still signed in. */}
                      {pending.unauthorized && signInReturnTo
                        ? sessionMessage(isSignedIn, "ask your question")
                        : pending.error}
                    </p>
                    {pending.unauthorized && signedOut ? (
                      <SignInAgain returnTo={pending.unauthorized.returnTo} />
                    ) : (
                      <button type="button" onClick={() => void ask(pending.q)} className={BUTTON_CLASS}>
                        Try again
                      </button>
                    )}
                  </div>
                )}
              </Turn>
            ),
          ]}
        </ol>
      )}
      </Messages>

      <p role="status" aria-label="Answer notice" className="sr-only">
        {notice}
      </p>

      <QuestionBox
        label={questionLabel}
        value={query}
        onChange={setQuery}
        onSend={send}
        busy={loading}
        maxLength={maxLength}
        formRef={form}
        boxRef={box}
      />
    </>
  );
}
