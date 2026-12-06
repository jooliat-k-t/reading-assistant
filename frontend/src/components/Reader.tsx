"use client"
import dynamic from "next/dynamic";
import {streamAsk} from "@/lib/api";
import type {Mode} from "@/lib/modes";
import { useRef,useState } from "react";
import AiPanel,{type AnswerStatus , type AskedRequest} from "@/components/AiPanel"


// this kind of import loads at runtime instead of build time, so it won't be included in the server bundle
const PdfViewer = dynamic(() => import("@/components/PdfViewer"),{
    ssr: false,
    loading: () => <p className="text-sm opacity-70">Loading PDF...</p>
})

export default function Reader() {
  const [status, setStatus] = useState<AnswerStatus>("idle");
  const [request, setRequest] = useState<AskedRequest | null>(null);
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState<string | null>(null);
  const requestIdRef = useRef(0);



  const handleAction = async (mode: Mode, selectedText: string) => {
    if (mode === "ask"){
      console.log ("needs question")
      return 
    }

    requestIdRef.current +=1;
    const requestId = requestIdRef.current
    const isCurrent = () => requestId === requestIdRef.current

    
    setAnswer("")
    setStatus("loading")
    setRequest({mode:mode ,selected_text:selectedText})
    setError(null)
    

    try{
      
      await streamAsk({mode:mode, selected_text:selectedText}, (chunk) => {
        if (isCurrent()){  
        setAnswer((prev) => prev+chunk)
        }
  
      })
      if (isCurrent()){
        setStatus("done")
      }
      console.log("Streaming completed.");
      
    } catch (err) {
      if (isCurrent()){
        setError(err instanceof Error ? err.message : "Something went wrong while streaming.")
        setStatus("error")
      }
    }
  } 
    return (
    <>
      <section aria-label="Book content" className="flex-1 overflow-y-auto p-8">
        <PdfViewer file="/prideAndPrejudice.pdf" onAction={handleAction} />
      </section>
      <AiPanel status={status} request={request} answer={answer} error={error} />
    </>
  );
   
}