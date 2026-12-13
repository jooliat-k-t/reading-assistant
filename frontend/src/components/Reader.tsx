"use client"
import dynamic from "next/dynamic";
import {streamAsk,UploadedBook} from "@/lib/api";
import type {Mode} from "@/lib/modes";
import { useRef,useState } from "react";
import AiPanel,{type AnswerStatus , type AskedRequest} from "@/components/AiPanel"
import UploadButton from "@/components/UploadButton";


// this kind of import loads at runtime instead of build time, so it won't be included in the server bundle
const PdfViewer = dynamic(() => import("@/components/PdfViewer"),{
    ssr: false,
    loading: () => <p className="text-sm opacity-70">Loading PDF...</p>
})

type OpenBook = UploadedBook & { file: File };

export default function Reader() {
  const [book, setBook] = useState<OpenBook | null>(null);
  const [status, setStatus] = useState<AnswerStatus>("idle");
  const [request, setRequest] = useState<AskedRequest | null>(null);
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState<string | null>(null);
  const controllerRef = useRef<AbortController | null>(null);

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

    try {
      await streamAsk({ mode, selected_text: selectedText, question }, (chunk) => {
        if (isCurrent()) {
          setAnswer((prev) => prev + chunk);
        }
      },controller.signal,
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
  
    return (
    <>
      <section aria-label="Book content" className="flex-1 overflow-y-auto p-8">
        <div className="mb-4 flex items-center gap-3 text-sm">
          <UploadButton onUploaded={(uploaded, file) => setBook({ ...uploaded, file })} />
          {book && (
            <p className="opacity-70">
              {book.filename}: {book.page_count} pages, {book.chunk_count} chunks
            </p>
          )}
        </div>
        <PdfViewer file="/prideAndPrejudice.pdf" onAction={handleAction} />
      </section>
      <AiPanel status={status} request={request} answer={answer} error={error} onAsk={handleAsk} />
    </>
  );
   
}