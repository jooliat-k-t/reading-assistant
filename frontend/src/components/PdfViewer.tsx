"use client";

import {useState} from "react";
import { Document, Page, pdfjs } from "react-pdf";
import "react-pdf/dist/Page/AnnotationLayer.css";
import "react-pdf/dist/Page/TextLayer.css";

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
    "pdfjs-dist/build/pdf.worker.min.mjs",
    import.meta.url,
).toString();

type PdfViewerProps = {
    file: string;
};


export default function PdfViewer({ file }: PdfViewerProps) {
    const [numPages, setNumPages] = useState<number | null>(null);
    const [pageNumber, setPageNumber] = useState(1);

    const goToPrevPage = () => {
        setPageNumber((prevPageNumber) => Math.max(prevPageNumber - 1, 1));
    };

    const goToNextPage = () => {
        setPageNumber((prevPageNumber) => Math.min(prevPageNumber + 1, numPages ?? 1));
    };

    const handlePointerUp = () =>{
        const text = window.getSelection()?.toString().replace(/\s+/g, " ").trim() ?? "";
        if (!text) return;
        console.log("Selected text:", text);


    }   
    return (
        <div className="flex flex-col items-center gap-4">
            <nav aria-label="Page Navigation" className="flex items-center gap-3 text-sm">
                <button
                    type="button"
                    onClick={goToPrevPage}
                    disabled={pageNumber <= 1}
                    className="rounded border border-black/15 px-3 py-1 disabled:opacity-40 dark:border-white/20"
                >
                    Previous
                
                </button>
                <span>
                    Page {pageNumber} of {numPages ?? "..."}
                </span>
                <button
                    type="button"
                    onClick={goToNextPage}
                    disabled={numPages === null  || pageNumber >= numPages}
                    className="rounded border border-black/15 px-3 py-1 disabled:opacity-40 dark:border-white/20"
                >
                    Next
                </button>
            </nav>
            <div onPointerUp={handlePointerUp} >
                <Document
                file={file}
                onLoadSuccess={({ numPages }) => setNumPages(numPages)}
                loading={<p className="text-sm opacity-70">Loading PDF...</p>}
                error={<p className="text-sm opacity-70">Failed to load PDF.</p>}
                suspense={false}
            >
                <Page pageNumber={pageNumber} width={700} />
            </Document>
            </div>
            
        </div>
    );
}