import { MODE_LABELS,type Mode } from "@/lib/modes";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Components } from "react-markdown";
import QuestionForm from "@/components/QuestionForm";
import ChatForm, { type ChatScope } from "@/components/ChatForm";
import type { PageRange } from "@/lib/api";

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
};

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

export default function AiPanel({ status, request, answer, error,onAsk,hasBook,onChat,chapterTitle,sources, onPageClick }: AiPanelProps) {
    return (
        <aside
            aria-label="AI Assistant"
            className="w-96 shrink-0 overflow-y-auto border-l border-black/10 p-4 dark:border-white/15"
        >
            <h2 className="text-sm font-semibold">AI Assistant</h2>
            {hasBook && <ChatForm onSubmit={onChat} chapterTitle={chapterTitle}/>}

            {!request ? (
                <p className="mt-2 text-sm opacity-75">Start by selecting some text and asking a question.</p>
            ):(
                <div className="mt-3 space-y-3 text-sm">
                    <p className="text-xs font-medium uppercase tracking-wide opacity-60">
                    {request.mode === "chat" ? "Your question" : MODE_LABELS[request.mode]}:
                    </p>
                    <blockquote className="line-clamp-3 border-l-2 border-black/20 pl-2 italic opacity-70 dark:border-white/25">
                        {request.selected_text}
                    </blockquote>
                    
                    {request.mode === "ask" && (
                    <QuestionForm
                        key={request.selected_text}
                        onSubmit={onAsk}
                        disabled={status === "loading"}
                    />
                    )}

                   
                    {status === "loading" && answer === "" && (
                        <p className = "animate-pulse opacity-70"> Thinking ... </p>

                    )}

                    {answer && (
                         <div aria-live="polite" className="prose prose-sm max-w-none dark:prose-invert">
                             <Markdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                                {answer}
                             </Markdown>
                         </div>
                     )}
                       {sources.length > 0 && (
                        <div className="flex flex-wrap items-center gap-2 text-xs">
                            <span className="opacity-60">Sources:</span>
                            {mergeRanges(sources).map((range) => (
                                <button
                                    key={`${range.page_start}-${range.page_end}`}
                                    type="button"
                                    onClick={() => onPageClick(range.page_start)}
                                    className="rounded border border-black/15 px-2 py-0.5 hover:bg-black/5 dark:border-white/20 dark:hover:bg-white/10"
                                >
                                    {formatRange(range)}
                                </button>
                            ))}
                        </div>
                    )} 
                    {status === "error" && (
                    <p role="alert" className="rounded border border-red-500/40 bg-red-500/10 p-2 text-red-600">
                        {error}
                     </p>
                    )}
            </div>
            )       
            }
        </aside>
    )
}     