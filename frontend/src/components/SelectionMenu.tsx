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
            className="absolute z-10 flex gap-1 rounded-md border border-black/15 bg-white p-1 text-sm shadow-md dark:border-white/20 dark:bg-neutral-900"
        >
          {isTooLong ? (
            <p className="flex-col px-2 py-1 text-red-600">
            Selection too long: {textLength.toLocaleString()} / {MAX_SELECTION_CHARS.toLocaleString()} characters
            </p>
            ) : (
                <>
                    {MODES.map((mode) => (
                        <button
                            key={mode}
                            type="button"
                            onClick={() => onSelect(mode)}
                            className="rounded px-2 py-1 hover:bg-black/5 dark:hover:bg-white/5"
                        >
                            {MODE_LABELS[mode]}
                        </button>
                    ))}
                    {onHighlight && (
                        <button
                            type="button"
                            onClick={onHighlight}
                            className="rounded border-l border-black/15 px-2 py-1 hover:bg-yellow-200/60 dark:border-white/20 dark:hover:bg-yellow-500/20"
                        >
                            Highlight
                        </button>
                    )}
                </>
            )}
        </div>
    );

}
