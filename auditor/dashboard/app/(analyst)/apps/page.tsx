"use client";

import { useCallback, useState } from "react";
import Link from "next/link";
import { CELL, Done, FIELD, GREEN, LINK, NewKey, Page, Problem, Section, type FreshKey } from "@/components/dashboard/apps/parts";
import { useSend } from "@/components/dashboard/apps/useSend";
import type { AppInList } from "@/lib/apps";
import { usePolling } from "@/lib/usePolling";

/** All apps, and a new one. Only for the admin: the routes under /api/apps and the database check that. */
export default function AppsPage() {
    const [apps, setApps] = useState<AppInList[] | null>(null);
    const [name, setName] = useState("");
    const [fresh, setFresh] = useState<FreshKey | null>(null);
    const [done, setDone] = useState("");
    const askNow = usePolling<{ apps: AppInList[] }>("/api/apps", ({ apps }) => setApps(apps), () => setApps(null));
    const { send, sending, error } = useSend(askNow);

    async function add() {
        setDone("");
        const answer = await send("/api/apps", { app: name });
        if (!answer) return;
        setFresh({ app: name, number: answer.number, key: String(answer.key) });
        setName("");
    }
    const putAway = useCallback(() => {
        setFresh(null);
        setDone("The key is put away. Open the app below to say what each of its actions needs.");
    }, []);

    return (
        <Page title="APPS" back="/" backTo="Back to the feed">
            <Section title="Add an app">
                <form onSubmit={(e) => { e.preventDefault(); if (name && !sending && !fresh) add(); }}>
                    <label htmlFor="name" className="block mb-1">Its name: small letters, digits and &quot;-&quot;, for example my-shop</label>
                    <div className="flex flex-wrap items-center gap-2">
                        <input id="name" value={name} onChange={(e) => setName(e.target.value)} maxLength={40} autoComplete="off" autoCapitalize="none" spellCheck={false}
                            className={`w-72 max-w-full ${FIELD}`} />
                        <button type="submit" disabled={!name || sending || !!fresh} className={GREEN}>ADD THIS APP</button>
                    </div>
                </form>
                <Problem text={error} />
                {fresh && <NewKey fresh={fresh} onGone={putAway} />}
                <Done text={done} />
            </Section>

            <Section title="All apps">
                {!apps ? <p>Loading…</p> : (
                    <div className="overflow-x-auto">
                        <table className="w-full">
                            <thead className="text-zinc-400">
                                <tr>{["App", "Working keys", "Settings", "Batches, questions and new sessions a second"].map((head) => <th key={head} scope="col" className={CELL}>{head}</th>)}</tr>
                            </thead>
                            <tbody>
                                {apps.map(({ app, keys, settings, limits }) => (
                                    <tr key={app} className="border-t border-zinc-800">
                                        <th scope="row" className={CELL}><Link href={`/apps/${encodeURIComponent(app)}`} className={LINK}>{app}</Link></th>
                                        <td className={CELL}>{keys || <span className="text-amber-200">none</span>}</td>
                                        <td className={CELL}>{settings === null ? <span className="text-amber-200">none yet</span> : `number ${settings}`}</td>
                                        <td className={CELL}>{limits.behaviour}, {limits.questions}, {limits.sessions}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </Section>
        </Page>
    );
}
