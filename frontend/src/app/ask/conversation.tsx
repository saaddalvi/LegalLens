"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useEffectEvent, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Answer, prefersReducedMotion, Refusal } from "../answer-view";
import { BUTTON_CLASS } from "../ask-box";
import QuestionBox from "../chat/question-box";
import SignInAgain, { sessionMessage } from "../chat/sign-in-again";
import StageList from "../stage-list";
import { DISCLAIMER } from "@/lib/answer-text";
import type { Stage } from "@/lib/ask-types";
import { detectedLang } from "@/lib/ask-stream";
import type { ConversationRef, ConversationTurn } from "@/lib/conversation-types";
import { askHref, MAX_QUERY } from "@/lib/corpus";
import { failureMessage, type Failure } from "@/lib/law-conversation-requests";
import { conversationHref, NEW_HREF } from "./address";
import { useLawConversationRequests } from "./law-conversations";

const MISSING = "We could not find that conversation. It may have been deleted.";

// Where signing in again, once the session has ended, comes back to.
const signInReturnTo = (id: string | undefined, q?: string) =>
  id ? conversationHref(id) : q ? askHref(q) : NEW_HREF;

// `fresh` marks an answer that arrived while this page was open, which is revealed word by word;
// one loaded with the page is shown at once. `key` stays with a Query from being asked to being
// answered, whatever happens to the turns before it, so its question is never drawn afresh.
// `seen` marks one that was on the page when the page was left.
type Shown = ConversationTurn & { key: string; fresh: boolean; seen?: boolean };
type Pending = {
  key: string;
  q: string;
  stages: Stage[];
  // Why it was not answered. For a refused session token, what to say depends on whether the
  // reader is still signed in, and `returnTo` is where signing in again comes back to.
  failure: { message: string } | { returnTo: string } | null;
  // The Stage that was running when answering failed, when there was one.
  failedStage: string | null;
};

const waiting = (key: string, q: string): Pending => ({ key, q, stages: [], failure: null, failedStage: null });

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
      className={`flex flex-col gap-5 ${latest && live ? "min-h-[calc(100cqh-1.5rem)]" : ""}`}
    >
      <p
        ref={latest ? questionRef : undefined}
        tabIndex={-1}
        lang={detectedLang(query)}
        className="max-w-[85%] scroll-mt-4 self-end whitespace-pre-wrap break-words rounded-md bg-ledger px-4 py-2.5"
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
    <div ref={scroller} className="scroll-area @container-size relative min-h-0 flex-1 px-4">
      <div className="mx-auto flex min-h-full w-full max-w-2xl flex-col py-6">{children}</div>
    </div>
  );
}

// What is shown while the conversation is empty.
function Welcome() {
  return (
    <div className="my-auto flex flex-col gap-3">
      <p className="condensed text-balance text-3xl">Ask a question about Indian law</p>
      <p lang="hi" className="-mt-1 text-muted">
        आप हिंदी में भी पूछ सकते हैं।
      </p>
      <p role="note" className="measure text-sm text-muted">
        {DISCLAIMER}
      </p>
    </div>
  );
}

// The saved Queries and answers of one Law conversation, and the box for the next Query. Without a
// conversationId the first Query to be answered starts one. Each Query streams its Stages; a new
// Query cancels one still being answered, and so does leaving.
export default function Conversation({
  conversationId,
  initialQuery,
  focusBoxOnArrival = false,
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
  // A Query was answered and saved to this conversation.
  onSaved: (conversation: ConversationRef) => void;
  // The conversation to be loaded is no longer there.
  onMissing: (conversationId: string) => void;
  // A Query found this conversation gone; it carries on as a new one.
  onGone: (conversationId: string) => void;
  onStartNew: () => void;
}) {
  const { isLoaded, isSignedIn } = useAuth();
  const requests = useLawConversationRequests();
  // null while a saved conversation's turns are on their way.
  const [turns, setTurns] = useState<Shown[] | null>(() => (conversationId ? null : []));
  // Why the turns could not be loaded.
  const [loadFailure, setLoadFailure] = useState<Exclude<Failure, { kind: "aborted" }> | null>(null);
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
      setPending((p) => (p && p.failure === null ? null : p));
      setTurns((t) => t && t.map((turn) => ({ ...turn, seen: true })));
    },
    [],
  );

  const unloaded = turns === null;
  const missing = useEffectEvent(onMissing);
  useEffect(() => {
    const saved = conversationIdRef.current;
    if (!unloaded || !saved) return;
    const controller = new AbortController();
    (async () => {
      const loaded = await requests.load(saved, controller.signal);
      if (loaded.ok) {
        setTurns(loaded.value.map((t, i) => ({ ...t, key: `saved-${i}`, fresh: false })));
        return setLoadFailure(null);
      }
      if (loaded.failure.kind === "aborted") return;
      if (loaded.failure.kind === "gone") missing(saved);
      setLoadFailure(loaded.failure);
    })();
    return () => controller.abort();
  }, [unloaded, loads, requests]);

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
    // A Query tried again keeps the key it failed under.
    const key = pending?.failure && pending.q === q ? pending.key : `asked-${++asked.current}`;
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
    const failure = await requests.ask(q, {
      conversationId: conversationIdRef.current,
      signal: controller.signal,
      onStage: (stage) => {
        latest = stage.id;
        setPending((p) => p && { ...p, stages: [...p.stages, stage] });
      },
      onSaved: (conversation) => {
        conversationIdRef.current = conversation.id;
        onSaved(conversation);
      },
      onAnswer: (response) => answered({ key, query: q, response, fresh: true }),
    });
    if (!failure || failure.kind === "aborted") return;
    const failed = (why: NonNullable<Pending["failure"]>) => {
      unasked.current = undefined;
      setPending((p) => p && { ...p, failure: why, failedStage: latest });
    };
    if (failure.kind === "session") return failed({ returnTo: signInReturnTo(conversationIdRef.current, q) });
    if (failure.kind !== "gone") return failed({ message: failureMessage(failure) });
    // Deleted elsewhere: the next try starts a new one.
    if (conversationIdRef.current) onGone(conversationIdRef.current);
    conversationIdRef.current = undefined;
    setTurns([]);
    failed({ message: `${MISSING} Try again to start a new one.` });
  }

  function answered(turn: Shown) {
    unasked.current = undefined;
    flushSync(() => {
      setTurns((t) => [...(t ?? []), turn]);
      setPending(null);
      setNotice(
        turn.response.response_type === "refusal"
          ? "LegalLens could not answer that question."
          : turn.response.trust_label === "none"
            ? "LegalLens found no supporting source for that question."
            : "Your answer is ready.",
      );
    });
    // Focus comes back to the box for the next Query, unless the reader has moved elsewhere.
    const focused = document.activeElement;
    if (focused === document.body || focused === latestQuestion.current || form.current?.contains(focused))
      box.current?.focus({ preventScroll: true });
  }

  // A question offered by a refusal is asked at once.
  function askSuggestion(q: string) {
    void ask(q);
    // The button pressed stays with the refusal, so focus moves on to the new question.
    latestQuestion.current?.focus({ preventScroll: true });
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

  const loading = pending !== null && pending.failure === null;
  // The session has ended, so only signing in again can help.
  const signedOut = isSignedIn === false;
  if (loadFailure) {
    const gone = loadFailure.kind === "gone";
    function retry() {
      setLoadFailure(null);
      setLoads((n) => n + 1);
    }
    return (
      <Messages>
        <div role="alert" className="flex flex-col items-start gap-3 border-l-2 border-redtape pl-4">
          <p className="text-redtape">
            {gone
              ? MISSING
              : loadFailure.kind === "session"
                ? sessionMessage(isSignedIn, "read this conversation")
                : failureMessage(loadFailure)}
          </p>
          {loadFailure.kind === "session" && signedOut ? (
            <SignInAgain returnTo={signInReturnTo(conversationId)} />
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
      {turns.length === 0 && !pending && <Welcome />}

      {(turns.length > 0 || pending) && (
        <ol className="flex flex-col gap-10">
          {/* One list, so a question keeps its place in the page when its answer arrives. */}
          {[
            ...turns.map((t, i) => (
              <Turn key={t.key} query={t.query} questionRef={latestQuestion} latest={!pending && i === turns.length - 1} live={t.fresh}>
                {t.response.response_type === "refusal" ? (
                  <Refusal
                    result={t.response}
                    onSuggestion={askSuggestion}
                    instant={!t.fresh || t.seen}
                  />
                ) : (
                  <Answer result={t.response} query={t.query} instant={!t.fresh || t.seen} scope={`turn-${i}-`} />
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
                {pending.failure && (
                  <div role="alert" className="flex flex-col items-start gap-3 border-l-2 border-redtape pl-4">
                    <p className="text-redtape">
                      {/* A refused token ends a session, or is a passing fault while still signed in. */}
                      {"returnTo" in pending.failure
                        ? sessionMessage(isSignedIn, "ask your question")
                        : pending.failure.message}
                    </p>
                    {"returnTo" in pending.failure && signedOut ? (
                      <SignInAgain returnTo={pending.failure.returnTo} />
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
        label="Ask a question about Indian law"
        value={query}
        onChange={setQuery}
        onSend={send}
        busy={loading}
        maxLength={MAX_QUERY}
        formRef={form}
        boxRef={box}
      />
    </>
  );
}
