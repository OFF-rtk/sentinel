"use client";

import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { CELL, FIELD, FOCUS, GREEN, GREY, LINK, RED } from "./styles";

export { CELL, FIELD, GREEN, GREY, LINK, RED };

export const when = (at: string) => new Date(at).toLocaleString();

export function Page({ title, back, backTo, children }: { title: string; back: string; backTo: string; children: React.ReactNode }) {
    return (
        <main className="min-h-screen bg-black font-mono text-xs text-zinc-300">
            <header className="p-4 border-b border-green-900/30 bg-black/80">
                <Link href={back} className={`inline-flex items-center gap-1.5 text-zinc-400 hover:text-white ${FOCUS}`}><ArrowLeft className="w-3.5 h-3.5" aria-hidden />{backTo}</Link>
                <h1 className="mt-2 text-2xl font-bold tracking-tighter text-white break-words">{title}</h1>
            </header>
            <div className="max-w-4xl p-4 space-y-8">{children}</div>
        </main>
    );
}

export function Section({ title, children }: { title: string; children: React.ReactNode }) {
    return (
        <section aria-label={title} className="space-y-3">
            <h2 className="pb-1 border-b border-zinc-800 text-sm font-bold text-white">{title}</h2>
            {children}
        </section>
    );
}

export const Problem = ({ text }: { text: string }) => text ? <p role="alert" className="font-bold text-amber-200 break-words">{text}</p> : null;

/** What was done. It takes the focus, because the button that did it may be gone. */
export function Done({ text }: { text: string }) {
    const place = useRef<HTMLParagraphElement>(null);
    useEffect(() => { if (text) place.current?.focus(); }, [text]);
    return <p role="status" ref={place} tabIndex={-1} className="font-bold text-green-400 outline-none empty:hidden">{text}</p>;
}

/** Puts a text into the clipboard. `copied` says how that went. */
export function useCopy(text: string) {
    const [copied, setCopied] = useState("");
    async function copy() {
        try {
            await navigator.clipboard.writeText(text);
            setCopied("Copied.");
        } catch {
            setCopied("The browser didn't allow that. Select it and copy it yourself.");
        }
    }
    return { copy, copied };
}

/** Something that is shown only now, such as a key. It is nowhere but in the page's memory, and not even there once the page is left. */
export function ShownOnce({ label, value, onGone, children }: { label: string; value: string; onGone: () => void; children: React.ReactNode }) {
    const place = useRef<HTMLDivElement>(null);
    const { copy, copied } = useCopy(value);

    useEffect(() => place.current?.focus(), []);
    useEffect(() => {
        // A browser can keep a page as it was, and show it again with "back"
        const forget = () => flushSync(onGone);
        window.addEventListener("pagehide", forget);
        return () => window.removeEventListener("pagehide", forget);
    }, [onGone]);

    return (
        <div ref={place} tabIndex={-1} role="group" aria-label={label} className="p-3 rounded border border-green-600 bg-green-950/40 space-y-2 outline-none">
            <p>{children}</p>
            <code className="block p-2 bg-black rounded text-green-300 break-all select-all">{value}</code>
            <div className="flex flex-wrap items-center gap-2">
                <button type="button" onClick={copy} className={GREEN}>COPY</button>
                <button type="button" onClick={onGone} className={GREY}>I HAVE SAVED IT</button>
                <span role="status">{copied}</span>
            </div>
        </div>
    );
}

export type FreshKey = { app: string; number: unknown; key: string };

export const NewKey = ({ fresh, onGone }: { fresh: FreshKey; onGone: () => void }) => (
    <ShownOnce label={`The new key of ${fresh.app}`} value={fresh.key} onGone={onGone}>
        <strong className="text-white">Key {String(fresh.number)} of {fresh.app}. It is shown only now.</strong> Put it in the settings of the app&apos;s backend, never in a page or an app on a phone.
    </ShownOnce>
);
