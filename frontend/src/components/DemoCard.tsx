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
        <div className="card flex flex-col gap-5 p-5 sm:flex-row">
            {/* A little leather-bound cover. */}
            <div
                aria-hidden
                className="flex aspect-[3/4] w-28 shrink-0 flex-col justify-between rounded-lg border border-black/20 bg-[linear-gradient(155deg,#3d2a19,#6e4524)] p-3 text-[#f3e2bf] shadow-soft"
            >
                <span className="font-serif text-sm leading-tight">The Adventures of Sherlock Holmes</span>
                <span className="text-[9px] uppercase tracking-[0.2em] opacity-70">Conan Doyle</span>
            </div>
            <div className="min-w-0">
                <p className="eyebrow">Try it free · no sign-in</p>
                <h3 className="mt-1 font-serif text-2xl font-semibold tracking-tight">{book.filename}</h3>
                <p className="mt-1 text-sm text-muted">Arthur Conan Doyle · {book.page_count} pages</p>
                <p className="mt-3 text-sm">
                    Ask things like <q className="italic">Who is Irene Adler?</q> or{" "}
                    <q className="italic">How did Holmes solve the Red-Headed League?</q>
                </p>
                {error && <p role="alert" className="mt-2 text-sm text-red-600">{error}</p>}
                <button type="button" onClick={handleOpen} disabled={opening} className="btn-primary mt-4">
                    {opening ? "Opening..." : "Open the demo book →"}
                </button>
            </div>
        </div>
    );
}
