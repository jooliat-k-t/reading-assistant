import { useState } from "react";

const MAX_QUESTION_CHARS = 1_000;
type QuestionFormProps = {
  onSubmit: (question: string) => void;
  disabled: boolean;
};

export default function QuestionForm({ onSubmit, disabled }: QuestionFormProps) {
  const [question, setQuestion] = useState("");
  const trimmed = question.trim();
  const canSubmit = trimmed.length > 0 && !disabled;


  const submit = () => {
    if (canSubmit) {
      onSubmit(trimmed);
    }
  };

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
      className="space-y-2"
    >
      <label htmlFor="question" className="sr-only">
        Your question about the passage
      </label>

      <textarea
        id="question"
        value={question}
        onChange={(e) => setQuestion(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            submit();
          }
        }}
        maxLength={MAX_QUESTION_CHARS}
        rows={3}
        autoFocus
        placeholder="What do you want to know about this passage?"
        className="w-full resize-none rounded border border-black/15 bg-transparent p-2 dark:border-white/20"
      />
      <div className="flex items-center justify-between text-xs">
        <span className="opacity-60">
          {question.length} / {MAX_QUESTION_CHARS}
        </span>
        <button
          type="submit"
          disabled={!canSubmit}
          className="rounded border border-black/15 px-3 py-1 disabled:opacity-40 dark:border-white/20"
        >
          Ask
        </button>
      </div>
      
      
        

    </form>
  )
}