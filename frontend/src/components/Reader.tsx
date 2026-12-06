"use client"
import dynamic from "next/dynamic";
import {streamAsk} from "@/lib/api";
import type {Mode} from "@/lib/modes";



// this kind of import loads at runtime instead of build time, so it won't be included in the server bundle
const PdfViewer = dynamic(() => import("@/components/PdfViewer"),{
    ssr: false,
    loading: () => <p className="text-sm opacity-70">Loading PDF...</p>
})

export default function Reader() {

  const handleAction = async (mode: Mode, selectedText: string) => {
    if (mode === "ask"){
      console.log ("needs question")
      return 
    }

    console.log(" Asking Mode:", mode, "| Text:", selectedText);
    try{
      await streamAsk({mode:mode, selected_text:selectedText}, (chunk) => console.log("Received chunk:", chunk));
      console.log("Streaming completed.");
    } catch (error) {
      console.error("Error occurred while streaming ask/:", error);
    }
  }  
  return (<PdfViewer file="/prideAndPrejudice.pdf" onAction={handleAction}/>);
}