import { useEffect, useState, type ReactNode } from "react";
import { getBooks, getBookFile, type LibraryBook } from "@/lib/api";

type LibraryProps = {
    onOpen: (book: LibraryBook, file: File) => void;
    action?: ReactNode;   // shown next to the heading, e.g. the upload button
};

// "my-book.pdf" -> "my-book"
const bookTitle = (filename: string) => filename.replace(/\.pdf$/i, "");

export default function Library({ onOpen, action }: LibraryProps) {
    const [books, setBooks] = useState<LibraryBook[] | null>(null); // null = still loading
    const [openingId, setOpeningId] = useState<string | null>(null);
    const [error, setError] = useState<string | null>(null);

    // Load the list once, when the library appears on screen.
    useEffect(() => {
        let ignore = false;
        getBooks()
            .then((list) => {
                if (!ignore) setBooks(list);
            })
            .catch((err) => {
                if (!ignore) setError(err instanceof Error ? err.message : "Could not load your books.");
            });
        return () => {
            ignore = true;
        };
    }, []);

    const handleOpen = async (book: LibraryBook) => {
        setError(null);
        setOpeningId(book.book_id);
        try {
            const file = await getBookFile(book);
            onOpen(book, file);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not open this book.");
            setOpeningId(null);
        }
    };

    return (
        <section aria-label="Your library" className="mt-12">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <h3 className="font-serif text-2xl font-semibold tracking-tight">Your library</h3>
                {action}
            </div>
            {error && <p role="alert" className="mb-3 text-sm text-red-600">{error}</p>}
            {books === null && !error && <p className="text-sm text-muted">Loading your books...</p>}
            {books?.length === 0 && (
                <p className="rounded-2xl border border-dashed border-line p-6 text-center text-sm text-muted">
                    No books yet. Upload a PDF to start your shelf.
                </p>
            )}

            <ul className="grid grid-cols-[repeat(auto-fill,minmax(170px,1fr))] gap-4">
                {books?.map((book) => (
                    <li key={book.book_id}>
                        <button
                            type="button"
                            onClick={() => handleOpen(book)}
                            disabled={openingId !== null}
                            className="card group flex h-full w-full flex-col p-3 text-left transition hover:-translate-y-0.5 hover:shadow-page disabled:opacity-50"
                        >
                            {/* A simple "cover": the title on a warm gradient. */}
                            <span
                                aria-hidden
                                className="mb-3 flex aspect-[3/4] items-end rounded-lg bg-gradient-to-br from-accent-soft to-accent/35 p-3 font-serif text-sm leading-snug text-accent-strong"
                            >
                                <span className="line-clamp-4">{bookTitle(book.filename)}</span>
                            </span>
                            <span className="line-clamp-2 text-sm font-medium">{bookTitle(book.filename)}</span>
                            <span className="mt-1 text-xs text-muted">
                                {openingId === book.book_id
                                    ? "Opening..."
                                    : `${book.page_count} pages · at p. ${book.last_page}`}
                            </span>
                        </button>
                    </li>
                ))}
            </ul>
        </section>
    );
}
