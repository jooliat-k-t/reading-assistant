import { Show, SignInButton, SignUpButton, UserButton } from "@clerk/nextjs";

type TopBarProps = {
  title: string | null;   // the open book, or null in the library
};

export default function TopBar({ title }: TopBarProps) {
  return (
    <header className="flex h-14 shrink-0 items-center justify-between gap-4 border-b border-line bg-surface/80 px-5 backdrop-blur">
      <h1 className="flex shrink-0 items-center gap-2 font-serif text-lg font-semibold tracking-tight">
        <span aria-hidden className="text-accent">❦</span>
        Book Reader
      </h1>

      <p className="min-w-0 truncate font-serif text-sm italic text-muted">
        {title ?? "Your reading room"}
      </p>

      <div className="flex shrink-0 items-center gap-2">
        <Show when="signed-out">
          <SignInButton mode="modal">
            <button type="button" className="btn-quiet">Sign in</button>
          </SignInButton>
          <SignUpButton mode="modal">
            <button type="button" className="btn-primary">Sign up</button>
          </SignUpButton>
        </Show>
        <Show when="signed-in">
          <UserButton />
        </Show>
      </div>
    </header>
  );
}
