import {MAX_SELECTION_CHARS,MODES,MODE_LABELS,type Mode} from "../lib/modes";

type SelectionMenuProps = {
    top:number;
    left:number;
    textLength:number;
    onSelect:(mode:Mode) => void;
    onHighlight?: () => void;   // optional: the button only shows when this is given
};

export default function SelectionMenu({top,left,textLength,onSelect,onHighlight}:SelectionMenuProps){
    const isTooLong = textLength > MAX_SELECTION_CHARS;
    return (
        <div
            role="toolbar"
            aria-label="Actions for the selected text"
            style={{top,left}}
            onPointerDown={(e) => e.preventDefault()}
            className="absolute z-10 flex gap-0.5 rounded-full border border-line bg-surface p-1 text-sm text-ink shadow-page"
        >
          {isTooLong ? (
            <p className="px-3 py-1 text-red-600">
            Selection too long: {textLength.toLocaleString()} / {MAX_SELECTION_CHARS.toLocaleString()} characters
            </p>
            ) : (
                <>
                    {MODES.map((mode) => (
                        <button
                            key={mode}
                            type="button"
                            onClick={() => onSelect(mode)}
                            className="rounded-full px-3 py-1 transition-colors hover:bg-accent-soft hover:text-accent-strong"
                        >
                            {MODE_LABELS[mode]}
                        </button>
                    ))}
                    {onHighlight && (
                        <button
                            type="button"
                            onClick={onHighlight}
                            className="ml-0.5 rounded-full border-l border-line px-3 py-1 transition-colors hover:bg-yellow-200/60 dark:hover:bg-yellow-500/20"
                        >
                            Highlight
                        </button>
                    )}
                </>
            )}
        </div>
    );

}
