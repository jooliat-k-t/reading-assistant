import { useEffect, useState } from "react";
import { getBooks, getBookFile, type LibraryBook } from "@/lib/api";

type LibraryProps = {
    onOpen: (book: LibraryBook, file: File) => void;
};

export default function Library({ onOpen }: LibraryProps) {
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
        <div className="max-w-xl text-sm">
            <h3 className="mb-3 text-base font-semibold">Your library</h3>
            {error && <p role="alert" className="mb-3 text-red-600">{error}</p>}
            {books === null && !error && <p className="opacity-70">Loading your books...</p>}
            {books?.length === 0 && <p className="opacity-70">No books yet. Upload a PDF to start.</p>}

            <ul className="flex flex-col gap-2">
                {books?.map((book) => (
                    <li key={book.book_id}>
                        <button
                            type="button"
                            onClick={() => handleOpen(book)}
                            disabled={openingId !== null}
                            className="flex w-full justify-between gap-3 rounded border border-black/15 px-3 py-2 text-left disabled:opacity-40 dark:border-white/20"
                        >
                            <span className="min-w-0 truncate">{book.filename}</span>
                            <span className="shrink-0 opacity-70">
                                {openingId === book.book_id ? "Opening..." : `${book.page_count} pages`}
                            </span>
                        </button>
                    </li>
                ))}
            </ul>
        </div>
    );
}

