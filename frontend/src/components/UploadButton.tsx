import { useRef, useState, type ChangeEvent } from "react";
import { uploadBook, type UploadedBook } from "@/lib/api";

type UploadButtonProps = {
    onUploaded: (book: UploadedBook, file: File) => void;
};

export default function UploadButton({ onUploaded }: UploadButtonProps) {
    const inputRef = useRef<HTMLInputElement>(null);
    const [isUploading, setIsUploading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const handleChange = async (e: ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        e.target.value = ""; // lets the user pick the same file again
        if (!file) return;

        
        setError(null)
        setIsUploading(true)
        try{
            const result = await uploadBook(file)
            onUploaded(result,file)
        }
        catch (err) {
            setError(err instanceof Error ? err.message : "Something went wrong while uploading.");
        }    
        finally{
            setIsUploading(false)
        }

    };

    return (
        <div className="flex items-center gap-3 text-sm">
            <input
                ref={inputRef}
                type="file"
                accept="application/pdf"
                onChange={handleChange}
                className="hidden"
            />
            <button
                type="button"
                onClick={() => inputRef.current?.click()}
                disabled={isUploading}
                className="rounded border border-black/15 px-3 py-1 disabled:opacity-40 dark:border-white/20"
            >
                {isUploading ? "Processing book..." : "Upload PDF"}
            </button>
            {error && <p role="alert" className="text-red-600">{error}</p>}
        </div>
    );
}