"use client";

import { useState } from "react";
import Link from "next/link";
import type { Block, Look, Verdict } from "@/lib/records";
import { text } from "@/lib/text";

/** The engine's reasons (engine/docs/decision-engine.md) */
const REASONS: Record<string, string> = {
    robot_mouse: "The mouse moved as no hand can.",
    strikes: "Strikes added up: behaviour data was missing again and again, or there was a block before.",
    forbidden_action: "This role may not do this there. The action stays forbidden after a lift.",
};
const ERRORS: Record<string, string> = {
    lifted_before: "Somebody else lifted this block before you.",
    judged_before: "Somebody else judged this case before you. The first verdict stays.",
    over: "This block has no effect any more, so there is nothing to lift.",
};
/** As in ../apps/useSend.ts: Postgres may have saved it although its answer got lost. */
const UNKNOWN = "Maybe it was saved: look at this case again before you repeat it.";
const BUTTON = "px-2.5 py-1 rounded text-[10px] font-bold cursor-pointer transition-colors disabled:bg-zinc-800 disabled:text-zinc-500 disabled:cursor-default";
const GREEN = `${BUTTON} bg-green-600 hover:bg-green-500 text-white`;
const GREY = `${BUTTON} bg-zinc-800 hover:bg-zinc-700 text-zinc-200`;

type Open = "lift" | "ALLOW" | "BLOCK";
const when = (at: string) => new Date(at).toLocaleString();

/** What people decided about a case, and what the one who looks at it can do: judge it, lift its block. */
export default function PersonStrip({ url, ofCase, verdict, block, looks, onDone }:
    { url: string; ofCase: string; verdict: Verdict | null; block: Block | null; looks: Look[]; onDone: () => void }) {
    const [open, setOpen] = useState<Open | null>(null);
    const [reason, setReason] = useState("");
    const [sending, setSending] = useState(false);
    const [error, setError] = useState("");

    const choose = (next: Open | null) => { setOpen(next); setReason(""); setError(""); };

    async function send() {
        setSending(true);
        setError("");
        try {
            const answer = await fetch(`${url}/${open === "lift" ? "lift" : "verdict"}`, {
                method: "POST", headers: { "Content-Type": "application/json" },
                body: JSON.stringify(open === "lift" ? { reason } : { verdict: open, reason }),
            });
            if (answer.ok) return choose(null);
            if (answer.status >= 500) return setError(`The server had a problem. ${UNKNOWN}`);
            const { error } = await answer.json().catch(() => ({}));
            if (answer.status === 409) choose(null); // there is nothing left to send
            setError(answer.status === 401 ? "Your login has ended. Nothing was saved. Log in again."
                : ERRORS[error] ?? "That didn't work. Nothing was saved.");
        } catch {
            setError(`The server didn't answer. ${UNKNOWN}`);
        } finally {
            setSending(false);
            onDone();
        }
    }

    const ownBlock = block?.event_id === ofCase;
    const canLift = block && ownBlock && !block.lift && !block.over;
    const form = (
        <form className="mt-2 max-w-2xl" onSubmit={(e) => { e.preventDefault(); if (reason.trim() && !sending) send(); }}>
            <label htmlFor="reason" className="block text-zinc-400 mb-1">Why? Whoever opens this case can read it.</label>
            <textarea id="reason" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} rows={2} autoFocus
                className="w-full p-2 bg-zinc-900 border border-zinc-700 rounded text-zinc-200 focus:outline-none focus:border-green-600" />
            <div className="flex gap-2 mt-1">
                <button type="submit" disabled={!reason.trim() || sending} className={GREEN}>
                    {open === "lift" ? "LIFT IT" : `SAVE: ${open}`}
                </button>
                <button type="button" onClick={() => choose(null)} disabled={sending} className={GREY}>CANCEL</button>
            </div>
        </form>
    );

    return (
        <section aria-label="Decided by people" className="flex-none max-h-[45vh] overflow-y-auto px-4 py-2 border-b border-zinc-800 text-xs text-zinc-300 break-words space-y-2">
            {error && <p role="alert" className="text-amber-200 font-bold">{error}</p>}

            {block && (
                <div>
                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                        <p>
                            <strong className="text-red-300">
                                {block.lift ? "The engine blocked this session."
                                    : block.ended ? `The block of this session has ended (${when(block.ends_at)}).`
                                        : `The engine blocks this session until ${when(block.ends_at)}.`}
                            </strong>{" "}
                            {REASONS[block.reason] ?? text(block.reason)}
                            {block.ended && !block.over && !block.lift && " For 24 hours it still asks this device for more proof."}
                        </p>
                        {canLift && open !== "lift" && <button onClick={() => choose("lift")} className={GREEN}>LIFT THIS BLOCK</button>}
                        {!ownBlock && <Link href={`/investigate/${encodeURIComponent(block.event_id)}`} className="text-green-500 underline">Open the case where it began</Link>}
                    </div>
                    {block.lift && <p><strong className="text-green-400">Lifted by {block.lift.analyst}</strong>, {when(block.lift.at)}: {block.lift.reason}<span className="block text-zinc-500">If the session has ended meanwhile, the visitor starts a new one.</span></p>}
                    {canLift && open === "lift" && form}
                </div>
            )}

            {verdict ? (
                <p><strong className="text-zinc-100">Verdict of {verdict.analyst}: {verdict.verdict}</strong>, {when(verdict.at)}: {verdict.reason}</p>
            ) : (
                <div>
                    <div className="flex flex-wrap items-center gap-2">
                        <span>Your verdict: should this action go through?</span>
                        {(["ALLOW", "BLOCK"] as const).map((word) => (
                            <button key={word} onClick={() => choose(word)} aria-pressed={open === word} className={GREY}>
                                {word === "ALLOW" ? "YES, ALLOW" : "NO, BLOCK"}
                            </button>
                        ))}
                        <span className="text-zinc-500">It is kept, and changes nothing{canLift ? ": the block stays until you lift it" : ""}.</span>
                    </div>
                    {(open === "ALLOW" || open === "BLOCK") && form}
                </div>
            )}

            {looks.length > 0 && (
                <p className="text-[10px] text-zinc-500">Looked at by {looks.map((look) => `${look.analyst} (${when(look.at)})`).join(", ")}</p>
            )}
        </section>
    );
}
