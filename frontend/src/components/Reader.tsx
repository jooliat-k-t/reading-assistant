"use client"
import dynamic from "next/dynamic";


// this kind of import loads at runtime instead of build time, so it won't be included in the server bundle
const PdfViewer = dynamic(() => import("@/components/PdfViewer"),{
    ssr: false,
    loading: () => <p className="text-sm opacity-70">Loading PDF...</p>
})

export default function Reader() {
  return (<PdfViewer file="/prideAndPrejudice.pdf"/>);
}