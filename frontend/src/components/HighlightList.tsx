import { useState } from "react";
import type { Highlight, NewHighlight } from "@/lib/api";

// Must be <= the max_length of text and note in backend/main.py (5,000).
const MAX_HIGHLIGHT_CHARS = 5_000;

// A highlight the user picked but has not saved yet (no note, no id).
export type HighlightDraft = Omit<NewHighlight, "note">;

type HighlightListProps = {
  highlights: Highlight[];
  draft: HighlightDraft | null;
  saving: boolean;
  error: string | null;
  onSave: (note: string) => void;
  onCancel: () => void;
  onDelete: (id: number) => void;
  onPageClick: (page: number) => void;
};

type DraftFormProps = {
  draft: HighlightDraft;
  saving: boolean;
  onSave: (note: string) => void;
  onCancel: () => void;
};

// The "add a note and save" box shown after clicking Highlight.
function DraftForm({ draft, saving, onSave, onCancel }: DraftFormProps) {
  const [note, setNote] = useState("");
  const tooLong = draft.text.length > MAX_HIGHLIGHT_CHARS;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!tooLong && !saving) onSave(note);
      }}
      className="space-y-2 rounded border border-yellow-500/40 bg-yellow-200/30 p-3 dark:bg-yellow-500/10"
    >
      <p className="text-xs opacity-60">New highlight on p. {draft.page_number}</p>
      <blockquote className="line-clamp-4 border-l-2 border-yellow-500 pl-2 italic">{draft.text}</blockquote>
      {tooLong ? (
        <p className="text-red-600">
          Too long to highlight: {draft.text.length.toLocaleString()} / {MAX_HIGHLIGHT_CHARS.toLocaleString()} characters
        </p>
      ) : (
        <>
          <label htmlFor="highlight-note" className="sr-only">
            Note (optional)
          </label>
          <textarea
            id="highlight-note"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            maxLength={MAX_HIGHLIGHT_CHARS}
            rows={2}
            autoFocus
            placeholder="Add a note (optional)"
            className="w-full resize-none rounded border border-black/15 bg-transparent p-2 dark:border-white/20"
          />
        </>
      )}
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={tooLong || saving}
          className="rounded border border-black/15 px-3 py-1 disabled:opacity-40 dark:border-white/20"
        >
          {saving ? "Saving..." : "Save"}
        </button>
        <button type="button" onClick={onCancel} className="px-3 py-1 opacity-70 hover:opacity-100">
          Cancel
        </button>
      </div>
    </form>
  );
}

export default function HighlightList({
  highlights,
  draft,
  saving,
  error,
  onSave,
  onCancel,
  onDelete,
  onPageClick,
}: HighlightListProps) {
  return (
    <section aria-label="Highlights" className="mb-4 space-y-3 text-sm">
      {/* key: a new selection gets a fresh form, so the old note is cleared */}
      {draft && (
        <DraftForm
          key={`${draft.page_number}-${draft.text}`}
          draft={draft}
          saving={saving}
          onSave={onSave}
          onCancel={onCancel}
        />
      )}

      {error && (
        <p role="alert" className="rounded border border-red-500/40 bg-red-500/10 p-2 text-red-600">
          {error}
        </p>
      )}

      {highlights.length === 0 && !draft ? (
        <p className="opacity-70">No highlights yet. Select some text and click Highlight.</p>
      ) : (
        <ul className="space-y-2">
          {highlights.map((h) => (
            <li key={h.id} className="space-y-1 rounded border border-black/10 p-2 dark:border-white/15">
              <div className="flex items-center justify-between text-xs">
                <button
                  type="button"
                  onClick={() => onPageClick(h.page_number)}
                  className="rounded border border-black/15 px-2 py-0.5 hover:bg-black/5 dark:border-white/20 dark:hover:bg-white/10"
                >
                  p. {h.page_number}
                </button>
                <button
                  type="button"
                  onClick={() => onDelete(h.id)}
                  aria-label={`Delete highlight on page ${h.page_number}`}
                  className="opacity-60 hover:text-red-600 hover:opacity-100"
                >
                  Delete
                </button>
              </div>
              <blockquote className="border-l-2 border-yellow-500 pl-2 italic">{h.text}</blockquote>
              {h.note && <p className="whitespace-pre-wrap">{h.note}</p>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
