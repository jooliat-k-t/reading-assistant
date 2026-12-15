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
      className="mt-3 space-y-2 text-sm"
    >
      <fieldset className="flex gap-4">
        <legend className="sr-only">Chat with</legend>
        {SCOPES.map(({ value, label }) => (
          <label key={value} className="flex items-center gap-1">
            <input
              type="radio"
              name="scope"
              checked={scope === value}
              onChange={() => setScope(value)}
              disabled={value === "chapter" && !chapterTitle}
            />
            {label}
          </label>
        ))}
      </fieldset>
    
     {scope === "chapter" && (
        <p className="text-xs opacity-70">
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
          className="min-w-0 flex-1 rounded border border-black/15 bg-transparent p-2 dark:border-white/20"
          
        />
        <button
          type="submit"
          disabled={!canSubmit}
          className="rounded border border-black/15 px-3 py-1 disabled:opacity-40 dark:border-white/20"
        >
          Ask
        </button>
      </div>
    </form>
  );
}