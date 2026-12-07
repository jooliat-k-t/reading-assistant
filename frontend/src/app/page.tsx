import TopBar from "@/components/TopBar";
import Reader from "@/components/Reader";

export default function Home() {
  return (
    <div className = "flex h-dvh flex-col">
      <TopBar title="No Book Open"></TopBar>


      <main className="flex min-h-0 flex-1">
        <Reader />
      </main>
    </div>   
  );
}