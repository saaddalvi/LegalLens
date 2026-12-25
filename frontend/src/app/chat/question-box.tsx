import { useEffect, useId, useLayoutEffect } from "react";
import { BUTTON_CLASS, charactersLeft, DIMMED_BUTTON_CLASS } from "../ask-box";

// As tall as what is typed in it. CSS stops it at a few lines.
function fitHeight(box: HTMLTextAreaElement) {
  box.style.height = "auto";
  box.style.height = box.scrollHeight ? `${box.scrollHeight}px` : "";
}

// The box for the next Query, at the foot of the conversation. Enter sends and Shift+Enter adds
// a new line. It grows with what is typed, up to a few lines.
export default function QuestionBox({
  label,
  value,
  onChange,
  onSend,
  busy,
  maxLength,
  formRef,
  boxRef,
}: {
  // The accessible name of the box.
  label: string;
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  // An answer is being written, which sending would cancel.
  busy: boolean;
  // The longest Query the box takes, when it has a limit.
  maxLength?: number;
  formRef: React.RefObject<HTMLFormElement | null>;
  boxRef: React.RefObject<HTMLTextAreaElement | null>;
}) {
  const id = useId();
  const keysId = useId();
  const countId = useId();
  const count = maxLength === undefined ? "" : charactersLeft(value, maxLength);
  useLayoutEffect(() => {
    if (boxRef.current) fitHeight(boxRef.current);
  }, [value, boxRef]);

  // What is typed wraps afresh when the box changes width, as it does beside the sources panel.
  useEffect(() => {
    const box = boxRef.current;
    if (!box || typeof ResizeObserver !== "function") return;
    let width = box.clientWidth;
    const observer = new ResizeObserver(() => {
      if (box.clientWidth === width) return;
      width = box.clientWidth;
      if (width > 0) fitHeight(box); // it has none while the panel stands in its place
    });
    observer.observe(box);
    return () => observer.disconnect();
  }, [boxRef]);

  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key !== "Enter" || e.shiftKey) return;
    // Enter that picks a word from an input method belongs to it. Safari reports the one that
    // ends a composition only by its key code.
    if (e.nativeEvent.isComposing || e.keyCode === 229) return;
    e.preventDefault();
    onSend();
  }

  return (
    <div className="shrink-0 px-4 pt-2 pb-[max(1rem,env(safe-area-inset-bottom))] sm:pb-[max(1.75rem,env(safe-area-inset-bottom))]">
      {/* The whole box reads as the field, so its border shows the focus and it takes the click. */}
      <form
        ref={formRef}
        onSubmit={(e) => {
          e.preventDefault();
          onSend();
        }}
        onClick={(e) => {
          if (e.target === e.currentTarget) boxRef.current?.focus();
        }}
        className="mx-auto flex w-full max-w-2xl cursor-text items-end gap-2 rounded-md border border-muted/70 bg-ledger py-[5px] pr-[5px] pl-4 transition-colors has-[textarea:focus]:border-ink"
      >
        <label htmlFor={id} className="sr-only">
          {label}
        </label>
        <textarea
          id={id}
          ref={boxRef}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
          rows={1}
          maxLength={maxLength}
          enterKeyHint="send"
          aria-describedby={count ? `${keysId} ${countId}` : keysId}
          placeholder="Ask in English or Hindi"
          className="scroll-area block max-h-40 min-h-9 min-w-0 flex-1 resize-none border-0 bg-transparent py-1.5 text-base text-ink placeholder:text-muted focus-visible:outline-hidden!"
        />
        <p id={keysId} className="sr-only">
          Enter sends. Shift and Enter add a new line.
        </p>
        {/* An arrow while it only sends; spelt out while it would also cancel an answer. Filled once
            there is something to send. 36px to look at; the ::after keeps the 44px tap area. */}
        <button
          type="submit"
          aria-label={busy ? undefined : "Ask"}
          title={busy ? undefined : "Ask"}
          aria-disabled={!value.trim() || undefined}
          className={`${BUTTON_CLASS} ${DIMMED_BUTTON_CLASS} relative inline-flex h-9 shrink-0 cursor-pointer items-center justify-center rounded-sm! after:absolute after:-inset-1 ${busy ? "px-3! text-sm!" : "w-9 px-0!"}`}
        >
          {busy ? (
            "Ask this instead"
          ) : (
            <svg aria-hidden="true" viewBox="0 0 16 16" className="size-5" fill="none" stroke="currentColor" strokeWidth="1.75">
              <path d="M8 13V3.5M3.75 7.5 8 3.25l4.25 4.25" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          )}
        </button>
      </form>
      {count && (
        <p id={countId} className="mx-auto w-full max-w-2xl pt-1 pr-5 text-right text-sm text-muted tabular-nums">
          {count}
        </p>
      )}
    </div>
  );
}
