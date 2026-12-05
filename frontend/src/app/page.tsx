import TopBar from "@/components/TopBar";
import Reader from "@/components/Reader";

export default function Home() {
  return (
    <div className = "flex h-dvh flex-col">
      <TopBar title="No Book Open"></TopBar>


      <main className=" flex min-h-0 flex-1">
        <section aria-label="Book Content" className="flex-1 overflow-y-auto p-8">
          <Reader />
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