"use client";

import { useCallback, useState } from "react";
import Link from "next/link";
import { CELL, Done, GREEN, GREY, LINK, NewKey, Problem, RED, Section, when, type FreshKey } from "./parts";
import { useSend } from "./useSend";
import type { Key } from "@/lib/apps";

/** The keys of an app: one more, or stop one. Changing over takes both: first the new one, then revoke the old one. */
export default function Keys({ url, app, keys, onDone }: { url: string; app: string; keys: Key[]; onDone: () => void }) {
    const [fresh, setFresh] = useState<FreshKey | null>(null);
    const [asked, setAsked] = useState<number | null>(null); // the key that may be revoked, before the second click
    const [done, setDone] = useState("");
    const { send, sending, error } = useSend(onDone);

    async function add(test: boolean) {
        setDone("");
        const answer = await send(`${url}/keys`, { test });
        if (answer) setFresh({ app, number: answer.number, key: String(answer.key) });
    }
    async function revoke(id: number) {
        setDone("");
        const answer = await send(`${url}/keys/${id}/revoke`, {});
        setAsked(null);
        if (answer) setDone(`Key ${id} is revoked. The engine stops taking it within 60 seconds.`);
    }
    const putAway = useCallback(() => {
        setFresh(null);
        setDone("The key is put away.");
    }, []);

    const real = keys.filter((key) => !key.test && !key.revoked_at);
    return (
        <Section title="Keys">
            <p>To change a key without a break: make a new one, use it everywhere, then revoke the old one. <Link href="/connect" className={LINK}>How to connect</Link> has a place to try a key for tests.</p>
            <div className="flex flex-wrap gap-2">
                <button type="button" onClick={() => add(false)} disabled={sending || !!fresh} className={GREEN}>NEW KEY</button>
                <button type="button" onClick={() => add(true)} disabled={sending || !!fresh} className={GREY}>NEW KEY FOR TESTS</button>
            </div>
            <Problem text={error} />
            {fresh && <NewKey fresh={fresh} onGone={putAway} />}
            <Done text={done} />
            {!keys.length ? <p>This app has no key.</p> : (
                <div className="overflow-x-auto">
                    <table className="w-full">
                        <thead className="text-zinc-400"><tr>{["Key", "For", "Made", "State"].map((head) => <th key={head} scope="col" className={CELL}>{head}</th>)}</tr></thead>
                        <tbody>
                            {keys.map((key) => (
                                <tr key={key.id} className="border-t border-zinc-800">
                                    <th scope="row" className={CELL}>{key.id}</th>
                                    <td className={CELL}>{key.test ? "tests: fixed answers, nothing is kept" : "real questions"}{key.from_settings && ", from .env"}</td>
                                    <td className={CELL}>{when(key.created_at)}</td>
                                    <td className={CELL}>
                                        {key.revoked_at ? `revoked ${when(key.revoked_at)}`
                                            : <button type="button" onClick={() => setAsked(key.id)} aria-expanded={asked === key.id} disabled={sending} className={GREY}>REVOKE KEY {key.id}</button>}
                                        {asked === key.id && !key.revoked_at && (
                                            <div className="mt-2 space-y-2">
                                                <p>Whoever uses key {key.id} gets no answer any more. This can&apos;t be undone.
                                                    {real.length === 1 && real[0].id === key.id && <strong className="text-amber-200"> It is the last key for real questions of {app}.</strong>}</p>
                                                <div className="flex flex-wrap gap-2">
                                                    <button type="button" onClick={() => revoke(key.id)} disabled={sending} className={RED}>YES, REVOKE IT</button>
                                                    <button type="button" onClick={() => setAsked(null)} disabled={sending} className={GREY}>CANCEL</button>
                                                </div>
                                            </div>
                                        )}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </Section>
    );
}
