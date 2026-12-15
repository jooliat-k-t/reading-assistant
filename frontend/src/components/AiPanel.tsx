import { MODE_LABELS,type Mode } from "@/lib/modes";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Components } from "react-markdown";
import QuestionForm from "@/components/QuestionForm";
import ChatForm, { type ChatScope } from "@/components/ChatForm";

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

export default function AiPanel({ status, request, answer, error,onAsk,hasBook,onChat }: AiPanelProps) {
    return (
        <aside
            aria-label="AI Assistant"
            className="w-96 shrink-0 overflow-y-auto border-l border-black/10 p-4 dark:border-white/15"
        >
            <h2 className="text-sm font-semibold">AI Assistant</h2>
            {hasBook && <ChatForm onSubmit={onChat} />}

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