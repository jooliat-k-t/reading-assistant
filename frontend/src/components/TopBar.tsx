import { Show, SignInButton, SignUpButton, UserButton } from "@clerk/nextjs";

type TopBarProps = {
  title: string;
};

export default function TopBar({ title }: TopBarProps) {
  return (
    <header className="flex h-12 shrink-0 items-center gap-3 justify-between border-b border-black/10 px-4 dark:border-white/15">
      <h1 className="text-lg font-semibold shrink-0">Book Reader</h1>
      <h2 className="text-sm opacity-70 min-w-0 truncate ">{title}</h2>
      
      <div className="flex shrink-0 items-center gap-3 text-sm">
        <Show when="signed-out">
          <SignInButton mode="modal" />
          <SignUpButton mode="modal" />
        </Show>
        <Show when="signed-in">
          <UserButton />
        </Show>
      </div>
    </header>
  );

}