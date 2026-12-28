/** The look of the pages without a globe. Not in parts.tsx, because a page made on the server can't read words from a file for the browser. */
export const FOCUS = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-green-400";
const BUTTON = `px-2.5 py-1.5 rounded text-[11px] font-bold cursor-pointer transition-colors disabled:bg-zinc-800 disabled:text-zinc-500 disabled:cursor-default ${FOCUS}`;
export const GREEN = `${BUTTON} bg-green-700 hover:bg-green-600 text-white`;
export const GREY = `${BUTTON} bg-zinc-800 hover:bg-zinc-700 text-zinc-200`;
export const RED = `${BUTTON} bg-red-800 hover:bg-red-700 text-white`;
export const FIELD = `p-2 bg-zinc-900 border border-zinc-700 rounded text-zinc-200 [color-scheme:dark] ${FOCUS}`;
export const LINK = `text-green-500 underline ${FOCUS}`;
export const CELL = "py-1.5 pr-4 text-left align-top";
