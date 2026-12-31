"use client";

import {useState,useRef,useEffect,useCallback} from "react";
import { Document, Page, pdfjs } from "react-pdf";
import "react-pdf/dist/Page/AnnotationLayer.css";
import "react-pdf/dist/Page/TextLayer.css";

import SelectionMenu from "@/components/SelectionMenu";   // NEW
import type { Mode } from "@/lib/modes"; 

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
    "pdfjs-dist/build/pdf.worker.min.mjs",
    import.meta.url,
).toString();

type PdfViewerProps = {
    file: File;
    pageNumber : number;
    onPageChange : (page:number) => void;
    onAction : (mode: Mode, selected_text: string) => void;  // NEW
    onHighlight?: (text: string, page: number) => void;
};

type ActiveSelection = {                                  // NEW
  text: string;
  top: number;
  left: number;
};

const MENU_WIDTH = 400; // approximate width of the SelectionMenu in px


export default function PdfViewer({ file,pageNumber,onPageChange, onAction, onHighlight }: PdfViewerProps) {
    const [numPages, setNumPages] = useState<number | null>(null);
    const wrapperRef = useRef<HTMLDivElement>(null);                                       // NEW
    const [activeSelection, setActiveSelection] = useState<ActiveSelection | null>(null);
    

    const goToPrevPage = useCallback(() => {
        setActiveSelection(null);   
        onPageChange(Math.max(pageNumber-1,1));
    },[pageNumber,onPageChange]);

    const goToNextPage = useCallback(() => {
        setActiveSelection(null);   
        // if numPages is null use 1
        onPageChange(Math.min(pageNumber+1,numPages?? 1)) 

    },[numPages,pageNumber,onPageChange]);

    useEffect(()=>{
        const handleKeyDown = (e:KeyboardEvent) =>{
            if ((e.target as HTMLElement).closest("input, textarea")){
                return 
            }
            else if (e.altKey ||e.ctrlKey ||e.metaKey){
                return
            }
            else if(e.key === "ArrowLeft" ){
                goToPrevPage()
                e.preventDefault()

            }
            else if (e.key === "ArrowRight" ){
                goToNextPage()
                e.preventDefault()
            } 
            
        }
        window.addEventListener("keydown",handleKeyDown)
        return ()=> window.removeEventListener("keydown",handleKeyDown)
    },[goToPrevPage,goToNextPage])

    const handlePointerUp = () =>{
        const selection = window.getSelection();
        const text = selection?.toString().replace(/\s+/g, " ").trim() ?? "";

        if (!selection || !text || !wrapperRef.current) {
            setActiveSelection(null);                           // a plain click hides the menu
            return;
        }
        const rect = selection.getRangeAt(0).getBoundingClientRect();
        const wrapperRect = wrapperRef.current.getBoundingClientRect();
        
        const top = rect.bottom - wrapperRect.top + 8;
        const left = Math.max(0,Math.min(rect.left - wrapperRect.left, wrapperRect.width - MENU_WIDTH));

        setActiveSelection({ text, top, left });    
    }   

    const handleSelectMode = (mode: Mode) => {  
        if(activeSelection){
            onAction(mode, activeSelection.text);           
        }
        setActiveSelection(null);
        window.getSelection()?.removeAllRanges();
    };

    // The selection is always on the page being shown, so we send that page too.
    const handleHighlight = () => {
        if (activeSelection && onHighlight) {
            onHighlight(activeSelection.text, pageNumber);
        }
        setActiveSelection(null);
        window.getSelection()?.removeAllRanges();
    };
    return (
        <div className="flex flex-col items-center gap-4">
            <nav aria-label="Page Navigation" className="flex items-center gap-3 rounded-full border border-line bg-surface p-1 text-sm shadow-soft">
                <button
                    type="button"
                    onClick={goToPrevPage}
                    disabled={pageNumber <= 1}
                    className="btn-quiet"
                >
                    ← Previous
                </button>
                <span className="px-1 tabular-nums text-muted">
                    Page <span className="font-medium text-ink">{pageNumber}</span> of {numPages ?? "..."}
                </span>
                <button
                    type="button"
                    onClick={goToNextPage}
                    disabled={numPages === null  || pageNumber >= numPages}
                    className="btn-quiet"
                >
                    Next →
                </button>
            </nav>
            {/* The page sits on the "desk" like a sheet of paper. */}
            <div ref={wrapperRef} onPointerUp={handlePointerUp} className="relative overflow-hidden rounded-sm bg-white shadow-page">
                <Document
                file={file}
                onLoadSuccess={(pdf) => setNumPages(pdf.numPages)}
                loading={<p className="p-8 text-sm text-muted">Loading PDF...</p>}
                error={<p className="p-8 text-sm text-muted">Failed to load PDF.</p>}
                suspense={false}
            >
                <Page pageNumber={pageNumber} width={700} />
            </Document>
            {activeSelection && (
            <SelectionMenu
                top={activeSelection.top}
                left={activeSelection.left}
                textLength={activeSelection.text.length}
                onSelect={handleSelectMode}
                onHighlight={onHighlight ? handleHighlight : undefined}
            />
            )}
            </div>
            
        </div>
    );
}