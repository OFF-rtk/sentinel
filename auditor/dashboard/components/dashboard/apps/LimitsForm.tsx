"use client";

import { useState } from "react";
import { Done, FIELD, GREEN, Problem, Section } from "./parts";
import { useSend } from "./useSend";
import type { Limits } from "@/lib/apps";

const LABELS: Record<keyof Limits, string> = { behaviour: "Batches of behaviour", questions: "Questions", sessions: "New sessions, and as many proofs" };

/** How much an app may send in a second. Only what was changed is sent, so two people who change different limits don't undo each other's. */
export default function LimitsForm({ url, limits, onDone }: { url: string; limits: Limits; onDone: () => void }) {
    const [written, setWritten] = useState<Partial<Record<keyof Limits, string>>>({});
    const [done, setDone] = useState("");
    const { send, sending, error } = useSend(onDone);
    const names = Object.keys(LABELS) as (keyof Limits)[];
    const changed = names.filter((name) => written[name] !== undefined && written[name] !== String(limits[name]));

    async function save() {
        setDone("");
        if (!await send(`${url}/limits`, Object.fromEntries(changed.map((name) => [name, Number(written[name])])))) return;
        setWritten({});
        setDone("The new limits are saved. They count within 60 seconds.");
    }

    return (
        <Section title="Limits: at most this many in a second">
            <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (changed.length && !sending) save(); }}>
                <div className="flex flex-wrap items-end gap-4">
                    {names.map((name) => (
                        <div key={name}>
                            <label htmlFor={`limit-${name}`} className="block mb-1">{LABELS[name]}</label>
                            <input id={`limit-${name}`} type="number" min={1} max={2 ** 31 - 1} required value={written[name] ?? limits[name]}
                                onChange={(e) => setWritten({ ...written, [name]: e.target.value })} className={`w-32 ${FIELD}`} />
                        </div>
                    ))}
                </div>
                <button type="submit" disabled={!changed.length || sending} className={GREEN}>SAVE LIMITS</button>
            </form>
            <Problem text={error} />
            <Done text={done} />
        </Section>
    );
}
