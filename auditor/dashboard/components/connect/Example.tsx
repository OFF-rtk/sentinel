"use client";

import { GREY, useCopy } from "@/components/dashboard/apps/parts";
import { FOCUS } from "@/components/dashboard/apps/styles";

/** A piece of code with a button that copies it. `name` tells a screen reader which one. A long line can be moved with the arrow keys. */
export default function Example({ code, name }: { code: string; name: string }) {
    const { copy, copied } = useCopy(code);
    return (
        <div className="rounded border border-zinc-800 bg-zinc-950">
            <pre tabIndex={0} role="group" aria-label={name} className={`p-3 overflow-x-auto scrollbar-dark text-xs leading-relaxed text-green-300 ${FOCUS}`}>{code}</pre>
            <div className="flex flex-wrap items-center gap-2 px-3 pb-3">
                <button type="button" onClick={copy} aria-label={`Copy: ${name}`} className={GREY}>COPY</button>
                <span role="status" className="text-xs">{copied}</span>
            </div>
        </div>
    );
}
