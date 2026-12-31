import {API_URL} from "@/lib/config"
import type {Mode} from "@/lib/modes"
import { getToken } from "@clerk/nextjs"

export type AskRequest = {
    mode: Mode;
    selected_text: string;
    question?: string;
};

type SseEvent = {
    event: string;
    data: string;
}

export type UploadedBook = {
    book_id: string;
    filename: string;
    page_count: number;
    chunk_count: number;
    size_bytes: number;
};

export type LibraryBook = {
    book_id: string;
    filename: string;
    page_count: number;
    chunk_count: number;
    last_page: number;
};

export type PageRange = {
    page_start: number;
    page_end: number;
};

export type Chapter = PageRange & {
    title: string;
    level: number;
};

export type HistoryTurn = {
    role: "user" | "assistant";
    content: string;
};

export type ChatRequest = {
    book_id: string;
    question: string;
    page_from?: number;
    page_to?: number;
    history?: HistoryTurn[];   // recent messages, so follow-up questions make sense
};

// What the backend actually searched for: the question rewritten + other wordings.
export type SearchPlan = {
    standalone: string;
    variants: string[];
};

export type ChatMessage = {
    role: "user" | "assistant";
    content: string;
    sources: PageRange[] | null;
    search_plan?: SearchPlan;   // only on questions asked in this session
};
//raw is "event: chunk\ndata: {...}"
function parseSseEvent(raw: string): SseEvent {
    let event = "message"
    const dataLines : string[] = [];
    for (const line of raw.split("\n")) {
        if (line.startsWith("event: ")) {
            event = line.slice("event: ".length);
        } else if (line.startsWith("data: ")) {
            dataLines.push(line.slice("data: ".length));
        }
    }
    return { event, data: dataLines.join("\n") };
}

// Turns a failed response into an Error with the backend's own message.
async function toError(response: Response): Promise<Error> {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    return new Error(
        typeof detail === "string" ? detail : `Request failed with status ${response.status}`,
    );
}

// Reads the event stream that /ask and /chat both send.
async function readAnswer(
    response: Response,
    onChunk: (text: string) => void,
    onSources?: (pages: PageRange[]) => void,
    onQueries?: (plan: SearchPlan) => void,
): Promise<void> {
    if (!response.ok || !response.body) {
        throw await toError(response);
    }

    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "";

    while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += value;

        let boundary = buffer.indexOf("\n\n");
        while (boundary !== -1) {
            const { event, data } = parseSseEvent(buffer.slice(0, boundary));
            buffer = buffer.slice(boundary + 2);
            if (event === "chunk") {
                onChunk(JSON.parse(data).text);
            } else if (event === "sources") {
                onSources?.(JSON.parse(data).pages);
            } else if (event === "queries") {
                onQueries?.(JSON.parse(data));
            } else if (event === "error") {
                throw new Error(JSON.parse(data).message);
            } else if (event === "done") {
                return;
            }
            boundary = buffer.indexOf("\n\n");
        }
    }

    throw new Error("Unexpected end of stream");
}

// demo = true: the free demo book. Those routes need no sign-in, so no token is sent.
export async function streamAsk(
    request : AskRequest,
    onChunk : (text:string) => void,
    signal?: AbortSignal,
    demo = false,
): Promise<void> {

    const response = await fetch(`${API_URL}${demo ? "/demo/ask" : "/ask"}`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            ...(demo ? {} : await authHeader()),
        },
        body: JSON.stringify(request),
        signal
    });
    
    await readAnswer(response,onChunk)
}

// Gets a Clerk token and puts it in the header FastAPI reads.
async function authHeader(): Promise<{ Authorization: string }> {
    const token = await getToken();
    if (!token) {
        throw new Error("Please sign in first.");
    }
    return { Authorization: `Bearer ${token}` };
}

export async function uploadBook(file: File): Promise<UploadedBook> {
    const formData = new FormData();
    formData.append("file", file);

    const response = await fetch(`${API_URL}/books`, {
        method: "POST",
        headers: await authHeader(),
        body: formData,
    });

    if (!response.ok) {
        const body = await response.json().catch(() => null);
        const detail = body?.detail;
        throw new Error(
            typeof detail === "string" ? detail : `Upload failed with status ${response.status}`,
        );
    }

    return response.json();
}

export async function streamChat(
    request: ChatRequest,
    onChunk: (text: string) => void,
    onSources: (pages: PageRange[]) => void,
    signal?: AbortSignal,
    demo = false,
    onQueries?: (plan: SearchPlan) => void,
): Promise<void> {
    const response = await fetch(`${API_URL}${demo ? "/demo/chat" : "/chat"}`,{
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            ...(demo ? {} : await authHeader()),
        },
        body: JSON.stringify(request),
        signal
    });
    
    await readAnswer(response, onChunk, onSources, onQueries)

}

export async function getChapters(bookId: string, demo = false): Promise<Chapter[]> {
    const response = demo
        ? await fetch(`${API_URL}/demo/chapters`)
        : await fetch(`${API_URL}/books/${bookId}/chapters`, { headers: await authHeader() });
    if (!response.ok) {
        throw await toError(response);
    }
    return response.json();
}


export async function getBooks(): Promise<LibraryBook[]> {
    const response = await fetch(`${API_URL}/books`, {
        headers: await authHeader(),
    });
    if (!response.ok) {
        throw await toError(response);
    }
    return response.json();
}

// Downloads the PDF and wraps it in a File, the same type an upload gives us.
export async function getBookFile(book: LibraryBook): Promise<File> {
    const response = await fetch(`${API_URL}/books/${book.book_id}/file`, {
        headers: await authHeader(),
    });
    if (!response.ok) {
        throw await toError(response);
    }
    return new File([await response.blob()], book.filename, { type: "application/pdf" });
}

// The free demo book: anyone can open it, signed in or not.
export async function getDemoBook(): Promise<LibraryBook> {
    const response = await fetch(`${API_URL}/demo`);
    if (!response.ok) {
        throw await toError(response);
    }
    return response.json();
}

export async function getDemoFile(book: LibraryBook): Promise<File> {
    const response = await fetch(`${API_URL}/demo/file`);
    if (!response.ok) {
        throw await toError(response);
    }
    return new File([await response.blob()], book.filename, { type: "application/pdf" });
}

export async function saveLastPage(bookId: string, lastPage: number): Promise<void> {
    const response = await fetch(`${API_URL}/books/${bookId}/last-page`, {
        method: "PUT",
        headers: {
            "Content-Type": "application/json",
            ...(await authHeader()),
        },
        body: JSON.stringify({ last_page: lastPage }),
    });
    if (!response.ok) {
        throw await toError(response);
    }
}



export async function getMessages(bookId: string): Promise<ChatMessage[]> {
    const response = await fetch(`${API_URL}/books/${bookId}/messages`, {
        headers: await authHeader(),
    });
    if (!response.ok) {
        throw await toError(response);
    }
    return response.json();
}

export type Highlight = {
    id: number;
    page_number: number;
    text: string;
    note: string | null;
};

// What we send to save one: everything except the id, which the database creates.
export type NewHighlight = Omit<Highlight, "id">;

export async function getHighlights(bookId: string): Promise<Highlight[]> {
    const response = await fetch(`${API_URL}/books/${bookId}/highlights`, {
        headers: await authHeader(),
    });
    if (!response.ok) {
        throw await toError(response);
    }
    return response.json();
}

export async function addHighlight(bookId: string, highlight: NewHighlight): Promise<Highlight> {
    const response = await fetch(`${API_URL}/books/${bookId}/highlights`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            ...(await authHeader()),
        },
        body: JSON.stringify(highlight),
    });
    if (!response.ok) {
        throw await toError(response);
    }
    return response.json();
}

export async function deleteHighlight(bookId: string, highlightId: number): Promise<void> {
    const response = await fetch(`${API_URL}/books/${bookId}/highlights/${highlightId}`, {
        method: "DELETE",
        headers: await authHeader(),
    });
    if (!response.ok) {
        throw await toError(response);
    }
}