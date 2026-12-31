import { MODE_LABELS,type Mode } from "@/lib/modes";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Components } from "react-markdown";
import QuestionForm from "@/components/QuestionForm";
import ChatForm, { type ChatScope } from "@/components/ChatForm";
import type { PageRange,ChatMessage,SearchPlan } from "@/lib/api";

export type AnswerStatus = "idle" | "loading" | "error" | "done";

export type AskedRequest ={
    mode: Mode | "chat";
    selected_text: string;
    
}

type AiPanelProps = {
    status: AnswerStatus;
    request: AskedRequest | null;
    answer: string;
    error: string | null;
    onAsk: (question: string) => void;
    hasBook: boolean;
    onChat: (question: string, scope: ChatScope) => void;
    chapterTitle: string | null;
    sources: PageRange[];
    onPageClick: (page: number) => void;
    history: ChatMessage[];
    searchPlan: SearchPlan | null;
};

type SourceListProps = {
  sources: PageRange[];
  onPageClick: (page: number) => void;
};

// Answers use the theme's ink and amber instead of the typography plugin's greys.
const PROSE =
  "prose prose-sm max-w-none font-serif leading-relaxed " +
  "[--tw-prose-body:var(--ink)] [--tw-prose-headings:var(--ink)] [--tw-prose-bold:var(--ink)] " +
  "[--tw-prose-bullets:var(--accent)] [--tw-prose-counters:var(--muted)] " +
  "[--tw-prose-links:var(--accent-strong)] [--tw-prose-quotes:var(--muted)] [--tw-prose-code:var(--ink)]";

const markdownComponents: Components = {
  a: ({ href, children }) => 
  <a 
    href={href} 
    target="_blank" 
    rel="noopener noreferrer"
    className="underline" 
    >

    {children}
</a>
    
}  



    // Turns the pages of the book chunks into a short, sorted list without repeats.
function mergeRanges(ranges: PageRange[]): PageRange[] {
  const sorted = [...ranges].sort((a, b) => a.page_start - b.page_start);
  const merged: PageRange[] = [];

  for (const r of sorted) {
    const last = merged[merged.length - 1];          // undefined when merged is empty
    if (last && r.page_start <= last.page_end ) {
      last.page_end = Math.max(last.page_end, r.page_end);   // overlaps or touches: stretch it
    } else {
      merged.push({ ...r });                         // a gap: start a new button
    }
  }
  return merged;
}


function formatRange({ page_start, page_end }: PageRange): string {
  return page_start === page_end ? `p. ${page_start}` : `pp. ${page_start}–${page_end}`;
}

// The "Sources: p. 3  pp. 7–9" buttons under an answer.
function SourceList({ sources, onPageClick }: SourceListProps) {
  if (sources.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5 text-xs">
      <span className="text-muted">From</span>
      {mergeRanges(sources).map((range) => (
        <button
          key={`${range.page_start}-${range.page_end}`}
          type="button"
          onClick={() => onPageClick(range.page_start)}
          className="chip"
        >
          {formatRange(range)}
        </button>
      ))}
    </div>
  );
}

// "Searched for": shows how the question was rewritten and the other wordings used.
function SearchPlanNote({ plan, question }: { plan: SearchPlan; question: string }) {
  const rewritten = plan.standalone !== question;
  return (
    <details className="rounded-xl border border-line bg-paper px-3 py-2 text-xs text-muted">
      <summary className="cursor-pointer select-none">
        {rewritten ? (
          <>Understood as <span className="font-serif italic text-ink">&ldquo;{plan.standalone}&rdquo;</span></>
        ) : (
          <>Searched {plan.variants.length + 1} ways</>
        )}
      </summary>
      <ul className="mt-2 list-disc space-y-0.5 pl-4 marker:text-accent">
        {[plan.standalone, ...plan.variants].map((query) => (
          <li key={query}>{query}</li>
        ))}
      </ul>
    </details>
  );
}

export default function AiPanel({ status, request, answer, error,onAsk,hasBook,onChat,chapterTitle,sources, onPageClick,history,searchPlan }: AiPanelProps) {
    return (
        <aside
            aria-label="AI Assistant"
            className="w-[400px] shrink-0 overflow-y-auto border-l border-line bg-surface px-5 py-5"
        >
            <p className="eyebrow">Reading companion</p>
            <h2 className="mt-1 font-serif text-xl font-semibold tracking-tight">Ask the book</h2>
            {hasBook && <ChatForm onSubmit={onChat} chapterTitle={chapterTitle}/>}
            
            {history.length > 0 && (
                <ol aria-label="Earlier questions" className="mt-5 space-y-4 text-sm">
                    {history.map((message, index) => (
                        <li key={index}>
                            {message.role === "user" ? (
                                <div className="ml-8 space-y-1.5">
                                    <p className="rounded-2xl rounded-br-md bg-accent-soft px-3.5 py-2 text-ink">{message.content}</p>
                                    {message.search_plan && (
                                        <SearchPlanNote plan={message.search_plan} question={message.content} />
                                    )}
                                </div>
                            ) : (
                                <div className="space-y-2">
                                    <div className={PROSE}>
                                        <Markdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                                            {message.content}
                                        </Markdown>
                                    </div>
                                    <SourceList sources={message.sources ?? []} onPageClick={onPageClick} />
                                </div>
                            )}
                        </li>
                    ))}
                </ol>
            )}
            {!request ? (
                history.length === 0 && (
                    <div className="mt-5 rounded-2xl border border-dashed border-line p-4 text-sm text-muted">
                        <p className="font-medium text-ink">Two ways to ask</p>
                        <ul className="mt-2 list-disc space-y-1 pl-4 marker:text-accent">
                            <li>Select text in the book, then pick Explain, Summarize, Simplify or Ask.</li>
                            <li>{hasBook ? "Type a question above" : "Open a book and type a question"} about this page, chapter or the whole book.</li>
                        </ul>
                    </div>
                )
            ):(
                <div className="mt-5 space-y-3 text-sm">
                    <p className="eyebrow">
                    {request.mode === "chat" ? "Your question" : MODE_LABELS[request.mode]}:
                    </p>
                    <blockquote className="line-clamp-3 border-l-2 border-accent pl-3 font-serif italic text-muted">
                        {request.selected_text}
                    </blockquote>
                    {searchPlan && <SearchPlanNote plan={searchPlan} question={request.selected_text} />}
                    
                    {request.mode === "ask" && (
                    <QuestionForm
                        key={request.selected_text}
                        onSubmit={onAsk}
                        disabled={status === "loading"}
                    />
                    )}

                   
                    {status === "loading" && answer === "" && (
                        <p className="flex items-center gap-2 text-muted">
                            <span aria-hidden className="size-2 animate-ping rounded-full bg-accent" />
                            Reading the book...
                        </p>

                    )}

                    {answer && (
                         <div aria-live="polite" className={PROSE}>
                             <Markdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                                {answer}
                             </Markdown>
                         </div>
                     )}
                    
                    <SourceList sources={sources} onPageClick={onPageClick} /> 
                    
                    {status === "error" && (
                    <p role="alert" className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-red-700 dark:text-red-300">
                        {error}
                     </p>
                    )}
            </div>
            )       
            }
        </aside>
    )
}     