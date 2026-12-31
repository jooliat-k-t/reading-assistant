import { useEffect, useState } from "react";
import { getDemoBook, getDemoFile, type LibraryBook } from "@/lib/api";

type DemoCardProps = {
    onOpen: (book: LibraryBook, file: File) => void;
};

// The free demo book: anyone can open it and ask questions, without signing in.
export default function DemoCard({ onOpen }: DemoCardProps) {
    const [book, setBook] = useState<LibraryBook | null>(null);
    const [opening, setOpening] = useState(false);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        let ignore = false;
        getDemoBook()
            .then((demo) => {
                if (!ignore) setBook(demo);
            })
            .catch(() => {
                if (!ignore) setBook(null);   // no demo loaded: show nothing
            });
        return () => {
            ignore = true;
        };
    }, []);

    if (!book) return null;

    const handleOpen = async () => {
        setError(null);
        setOpening(true);
        try {
            onOpen(book, await getDemoFile(book));
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not open the demo book.");
            setOpening(false);
        }
    };

    return (
        <div className="mb-8 max-w-xl rounded-lg border border-black/15 p-4 text-sm dark:border-white/20">
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide opacity-60">
                Try it free, no sign-in
            </p>
            <h3 className="text-base font-semibold">{book.filename}</h3>
            <p className="mt-1 opacity-75">
                Arthur Conan Doyle · {book.page_count} pages. Ask things like
                &ldquo;Who is Irene Adler?&rdquo; or &ldquo;How did Holmes solve the Red-Headed League?&rdquo;
            </p>
            {error && <p role="alert" className="mt-2 text-red-600">{error}</p>}
            <button
                type="button"
                onClick={handleOpen}
                disabled={opening}
                className="mt-3 rounded border border-black/15 px-3 py-1 disabled:opacity-40 dark:border-white/20"
            >
                {opening ? "Opening..." : "Open the demo book"}
            </button>
        </div>
    );
}
