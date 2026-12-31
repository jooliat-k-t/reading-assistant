import { useState } from "react";

export type ChatScope = "page" | "book" | "chapter";

const SCOPES: { value: ChatScope; label: string }[] = [
  { value: "page", label: "This page" },
  { value: "chapter", label: "This chapter" },
  { value: "book", label: "Whole book" },
];

type ChatFormProps = {
  onSubmit: (question: string, scope: ChatScope) => void;
  chapterTitle: string | null;
};

export default function ChatForm({ onSubmit ,chapterTitle }: ChatFormProps) {
  const [scope, setScope] = useState<ChatScope>("page");
  const [question, setQuestion] = useState("");
  const trimmed = question.trim();
  const canSubmit = trimmed !== "" && !(scope === "chapter" && !chapterTitle);

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!canSubmit) return;
        onSubmit(trimmed, scope);
        setQuestion("");
      }}
      className="mt-4 space-y-2.5 text-sm"
    >
      {/* Real radio buttons (good for keyboards and screen readers), styled as pills. */}
      <fieldset className="flex rounded-full border border-line bg-paper p-0.5">
        <legend className="sr-only">Chat with</legend>
        {SCOPES.map(({ value, label }) => (
          <label
            key={value}
            className="flex-1 cursor-pointer rounded-full px-2 py-1 text-center text-xs text-muted transition-colors has-checked:bg-accent has-checked:text-on-accent has-disabled:cursor-not-allowed has-disabled:opacity-40 has-focus-visible:outline-2 has-focus-visible:outline-accent"
          >
            <input
              type="radio"
              name="scope"
              checked={scope === value}
              onChange={() => setScope(value)}
              disabled={value === "chapter" && !chapterTitle}
              className="sr-only"
            />
            {label}
          </label>
        ))}
      </fieldset>
    
     {scope === "chapter" && (
        <p className="truncate font-serif text-xs italic text-muted">
          {chapterTitle ?? "This page isn't inside a chapter."}
        </p>
      )}

      <div className="flex gap-2">
        <input
          aria-label="Your question about the book"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          maxLength={1_000}
          placeholder="Ask about the book..."
          className="field min-w-0 flex-1"
        />
        <button
          type="submit"
          disabled={!canSubmit}
          className="btn-primary"
        >
          Ask
        </button>
      </div>
    </form>
  );
}