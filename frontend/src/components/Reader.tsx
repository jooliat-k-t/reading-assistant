"use client"
import TopBar from "@/components/TopBar";
import dynamic from "next/dynamic";
import {streamAsk,streamChat,getChapters,saveLastPage,getMessages,getHighlights,addHighlight,deleteHighlight,type ChatMessage,type Chapter,type Highlight,type HistoryTurn,type PageRange,type SearchPlan,type UploadedBook} from "@/lib/api";
import HighlightList, { type HighlightDraft } from "@/components/HighlightList";
import type {Mode} from "@/lib/modes";
import { useRef,useState,useEffect } from "react";
import AiPanel,{type AnswerStatus , type AskedRequest} from "@/components/AiPanel"
import UploadButton from "@/components/UploadButton" 
import type { ChatScope } from "@/components/ChatForm";
import Library from "@/components/Library";
import DemoCard from "@/components/DemoCard";
import { Show } from "@clerk/nextjs";

// this kind of import loads at runtime instead of build time, so it won't be included in the server bundle
const PdfViewer = dynamic(() => import("@/components/PdfViewer"),{
    ssr: false,
    loading: () => <p className="text-sm text-muted">Loading PDF...</p>
})



type BookInfo = Omit<UploadedBook, "size_bytes"> & { last_page?: number };
// demo: the free demo book. It needs no sign-in, and nothing about it is saved.
type OpenBook = BookInfo & { file: File; demo?: boolean };

export default function Reader() {
  const [book, setBook] = useState<OpenBook | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [status, setStatus] = useState<AnswerStatus>("idle");
  const [request, setRequest] = useState<AskedRequest | null>(null);
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState<string | null>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [sources, setSources] = useState<PageRange[]>([]);
  const [searchPlan, setSearchPlan] = useState<SearchPlan | null>(null);   // what /chat searched for
  const [history,setHistory] = useState<ChatMessage[]>([])
  const [highlights, setHighlights] = useState<Highlight[]>([]);
  const [draft, setDraft] = useState<HighlightDraft | null>(null);    // picked, not saved yet
  const [savingHighlight, setSavingHighlight] = useState(false);
  const [highlightError, setHighlightError] = useState<string | null>(null);
  const [showHighlights, setShowHighlights] = useState(false);
  // / Load the chapter list whenever a different book is opened.
  const bookId = book?.book_id;
  const isDemo = book?.demo ?? false;
  // The open book's id, readable after an await (state would be the old value there).
  const bookIdRef = useRef<string | undefined>(undefined);
  useEffect(() => {
    bookIdRef.current = bookId;
  }, [bookId]);

  // Load this book's highlights whenever a different book is opened.
  useEffect(() => {
    if (!bookId || isDemo) return;   // the demo book has no saved highlights
    let ignore = false;
    getHighlights(bookId)
      .then((list) => {
        if (!ignore) setHighlights(list);
      })
      .catch(() => {
        if (!ignore) setHighlights([]);
      });
    return () => {
      ignore = true;
    };
  }, [bookId, isDemo]);
  useEffect(() => {

    if (!bookId) return;
    let ignore = false;               // becomes true if another book is opened first
    getChapters(bookId, isDemo)
      .then((list) => {
        if (!ignore) setChapters(list);
      })
      .catch(() => {
        if (!ignore) setChapters([]); // no chapters: the "This chapter" option stays off
      });
    return () => {
      ignore = true;
    };
  }, [bookId, isDemo]);
    // Load the saved conversation whenever a different book is opened.
  useEffect(() => {
    if (!bookId || isDemo) return;   // demo chats aren't saved
    let ignore = false;
    getMessages(bookId)
      .then((list) => {
        if (!ignore) setHistory(list);
      })
      .catch(() => {
        if (!ignore) setHistory([]); // no history is better than an error while reading
      });
    return () => {
      ignore = true;
    };
  }, [bookId, isDemo]);

    // Save the reading position shortly after the page stops changing.
  useEffect(() => {
    if (!bookId || isDemo) return;   // the demo always opens at page 1
    const timer = setTimeout(()=>{saveLastPage(bookId, pageNumber).catch(() => {});},500)
    return ()=>{clearTimeout(timer)}
  }, [bookId, isDemo, pageNumber]);

  // The chapter the open page is in. findLast: a sub-chapter beats its parent,
  // and on a page where one chapter ends and the next starts, the new one wins.
  const currentChapter =
    chapters.findLast((c) => c.page_start <= pageNumber && pageNumber <= c.page_end) ?? null;

    // Sends a request and streams the answer into the panel.
  const startRequest = async (mode: Mode, selectedText: string, question?: string) => {
    
    controllerRef.current?.abort();           // cancel the previous request, if any
    const controller = new AbortController();
    controllerRef.current = controller;
    const isCurrent = () => controllerRef.current === controller;


    setRequest({ mode, selected_text: selectedText });
    setAnswer("");
    setError(null);
    setStatus("loading");
    setSources([])

    try {

      await streamAsk({ mode, selected_text: selectedText, question }, (chunk) => {
        if (isCurrent()) {
          setAnswer((prev) => prev + chunk);
        }
      },controller.signal, isDemo,
    );
      if (isCurrent()) {
        setStatus("done");
      }
    } catch (err) {
      if (isCurrent()) {
        setError(err instanceof Error ? err.message : "Something went wrong while streaming.");
        setStatus("error");
      }
    }
  };

  // Called by the selection menu.
  const handleAction = (mode: Mode, selectedText: string) => {
    if (mode === "ask") {
      // any answer still streaming must stop writing into the panel
      controllerRef.current?.abort();   // stop any answer that is still streaming
      controllerRef.current = null;

      setRequest({ mode, selected_text: selectedText });
      setAnswer("");
      setError(null);
      setStatus("idle");
      setSources([])
      return;
    }
    startRequest(mode, selectedText);
  };

  // Called by the question form.
  const handleAsk = (question: string) => {
    if (request) {
      startRequest("ask", request.selected_text, question);
    }
  };




    // Called by the chat form.
  const handleChat = async (question: string, scope: ChatScope) => {
    if (!book) return;

    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const isCurrent = () => controllerRef.current === controller;

    // For chat, the quote box shows the question instead of selected text.
    setRequest({ mode: "chat", selected_text: question });
    setAnswer("");
    setError(null);
    setStatus("loading");
    setSources([])

    const pages: { page_from?: number; page_to?: number } = 
    scope=== "page"    ? {page_from:pageNumber , page_to: pageNumber}:
    scope === "chapter" && currentChapter ? { page_from: currentChapter.page_start, page_to: currentChapter.page_end } :
    {}
    // :{} is same as  {page_from: 1 , page_to: book.page_count } 
    // The last 6 messages, so the backend can turn "what did he do next?" into a full question.
    // Older saved answers have the role misspelled, so anything not "user" counts as the assistant.
    const recent: HistoryTurn[] = history.slice(-6).map((m) => ({
      role: m.role === "user" ? "user" : "assistant",
      content: m.content.slice(0, 1_500),
    }));
    setSearchPlan(null);
    let fullAnswer = "";
    let answerSources: PageRange[] = [];
    let plan: SearchPlan | undefined;
    try {
      await streamChat(
        { book_id: book.book_id, question, ...pages, history: recent },
        (chunk) => {
          fullAnswer += chunk;
          if (isCurrent()) setAnswer((prev) => prev + chunk);
        },
        (pages) => {
          answerSources = pages;
          if (isCurrent()) setSources(pages);
        },            
        controller.signal,
        book.demo ?? false,
        (searched) => {
          plan = searched;
          if (isCurrent()) setSearchPlan(searched);
        },
      );
    if (isCurrent()) {
      setHistory((prev) => [
        ...prev,
        {role: "user", content: question, sources: null, search_plan: plan},
        {role: "assistant", content: fullAnswer, sources: answerSources}
      ]);
      setRequest(null);
      setAnswer("");
      setSources([]);
      setStatus("idle");
    }  
    } catch (err) {
      if (isCurrent()) {
        setError(err instanceof Error ? err.message : "Something went wrong while streaming.");
        setStatus("error");
      }
    }
  };

  // Called by the "Highlight" button in the selection menu: show the note box.
  const handleHighlight = (text: string, page: number) => {
    setDraft({ text, page_number: page });
    setHighlightError(null);
    setShowHighlights(true);
  };

  // Called by the note box's Save button.
  const handleSaveHighlight = async (note: string) => {
    if (!book || !draft) return;
    const forBook = book.book_id;
    setSavingHighlight(true);
    setHighlightError(null);
    try {
      const saved = await addHighlight(forBook, { ...draft, note: note.trim() || null });
      if (bookIdRef.current !== forBook) return;   // user opened another book meanwhile
      // Keep the same order as the backend: by page, then oldest first.
      setHighlights((prev) =>
        [...prev, saved].sort((a, b) => a.page_number - b.page_number || a.id - b.id),
      );
      setDraft(null);
    } catch (err) {
      if (bookIdRef.current === forBook) {
        setHighlightError(err instanceof Error ? err.message : "Could not save the highlight.");
      }
    } finally {
      setSavingHighlight(false);
    }
  };

  const handleDeleteHighlight = async (id: number) => {
    if (!book) return;
    const forBook = book.book_id;
    setHighlightError(null);
    try {
      await deleteHighlight(forBook, id);
      if (bookIdRef.current !== forBook) return;
      setHighlights((prev) => prev.filter((h) => h.id !== id));
    } catch (err) {
      if (bookIdRef.current === forBook) {
        setHighlightError(err instanceof Error ? err.message : "Could not delete the highlight.");
      }
    }
  };

  // One book's highlights must never show on another book.
  const resetHighlights = () => {
    setHighlights([]);
    setDraft(null);
    setHighlightError(null);
    setShowHighlights(false);
  };

    // Called by the upload button when a new book is ready.
  const handleUploaded = (uploaded: BookInfo, file: File, demo = false) => {
    resetHighlights();
    controllerRef.current?.abort();   // stop any answer that is still streaming
    controllerRef.current = null;

    setRequest(null);
    setAnswer("");
    setError(null);
    setStatus("idle");
    setPageNumber(uploaded.last_page ?? 1);
    setBook({ ...uploaded, file, demo });
    setChapters([]);
    setSources([])
    setHistory([]);

    
        
    
    
  };
    // Called by the "Back to library" button.
  const handleClose = () => {
    resetHighlights();
    setRequest(null);
    setAnswer("");
    setError(null);
    setStatus("idle");
    setChapters([]);
    setSources([])
    
    setPageNumber(1);
    setBook(null);
    setHistory([]);

    controllerRef.current?.abort();   // stop any answer that is still streaming
    controllerRef.current = null;
  };
  return (
    <div className="flex h-dvh flex-col bg-paper text-ink">
      <TopBar title={book?.filename ?? null} />
      <main className="flex min-h-0 flex-1">
        <section aria-label="Book content" className="flex-1 overflow-y-auto">
          {book ? (
            <div className="px-8 py-6">
              <div className="mx-auto mb-5 flex max-w-[760px] flex-wrap items-center gap-2">
                <button type="button" onClick={handleClose} className="btn-quiet">
                  ← Library
                </button>
                {book.demo ? (
                  <span className="chip pointer-events-none">Demo book · chats aren&apos;t saved</span>
                ) : (
                  <button
                    type="button"
                    onClick={() => setShowHighlights((show) => !show)}
                    aria-expanded={showHighlights}
                    className="btn"
                  >
                    Highlights ({highlights.length})
                  </button>
                )}
                <span className="ml-auto text-xs text-muted">
                  {book.page_count} pages · {book.chunk_count} passages indexed
                </span>
              </div>
              {showHighlights && (
                <div className="mx-auto max-w-[760px]">
                  <HighlightList
                    highlights={highlights}
                    draft={draft}
                    saving={savingHighlight}
                    error={highlightError}
                    onSave={handleSaveHighlight}
                    onCancel={() => setDraft(null)}
                    onDelete={handleDeleteHighlight}
                    onPageClick={setPageNumber}
                  />
                </div>
              )}
              <PdfViewer key={book.book_id} file={book.file} pageNumber={pageNumber} onPageChange={setPageNumber} onAction={handleAction} onHighlight={isDemo ? undefined : handleHighlight} />
            </div>
          ) : (
            <div className="mx-auto max-w-3xl px-8 py-12">
              <p className="eyebrow">Welcome</p>
              <h2 className="mt-2 font-serif text-4xl font-semibold leading-tight tracking-tight">
                Read with a companion who has read every page.
              </h2>
              <p className="mt-3 max-w-xl text-muted">
                Select any passage to have it explained, or ask about the whole book.
                Every answer tells you which pages it came from.
              </p>
              <div className="mt-8">
                <DemoCard onOpen={(demoBook, file) => handleUploaded(demoBook, file, true)} />
              </div>
              <Show when="signed-in">
                <Library onOpen={handleUploaded} action={<UploadButton onUploaded={handleUploaded} />} />
              </Show>
              <Show when="signed-out">
                <p className="mt-10 text-sm text-muted">
                  Sign in to upload your own books and keep your chats and highlights.
                </p>
              </Show>
            </div>
          )}
        </section>
        <AiPanel status={status} request={request} answer={answer} 
          error={error} onAsk={handleAsk} hasBook={book !== null} 
          onChat={handleChat} chapterTitle={currentChapter?.title ?? null}
          sources={sources} onPageClick={setPageNumber} history={history}
          searchPlan={request?.mode === "chat" ? searchPlan : null}
          />
      </main>
    </div>
  );
}
