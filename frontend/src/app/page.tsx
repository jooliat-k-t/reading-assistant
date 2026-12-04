import TopBar from "@/components/TopBar";

export default function Home() {
  return (
    <div className = "flex h-dvh flex-col">
      <TopBar title="No Book Openjustify-between pushes the app"></TopBar>


      <main className=" flex min-h-0 flex-1">
        <section aria-label="Book Content" className="flex-1 overflow-y-auto p-18">
          <div className="mx-auto max-w-prose space-y-4">
            {Array.from({ length:30},(_,i) =>(
              <p key={i}>
                Placeholder paragraph {i + 1}. The PDF will be shown here in a later step.
              </p>
            ))}
          </div>
        </section>  

        <aside
          aria-label="AI Assistant"
          className="w-96 shrink-0 overflow-y-auto border-l border-black/10 p-4 dark:border-white/15"
          >
            <h2 className="text-sm font-semibold">AI Assistant</h2>
            <p className="mt-2 text-sm opacity-70">
              Select text in the book to ask about it
            </p>
        </aside>

      </main>
    </div>
  );
}