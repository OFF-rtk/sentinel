"use client";

import { useCallback, useState } from "react";
import { CELL, Done, FIELD, GREEN, GREY, Page, Problem, RED, Section, ShownOnce, when } from "@/components/dashboard/apps/parts";
import { useSend } from "@/components/dashboard/apps/useSend";
import type { People, Person } from "@/lib/people";
import { usePolling } from "@/lib/usePolling";

type Fresh = { email: string; link: string; ends_at: string };

function state({ role, can_log_in, invited_until }: Person) {
    if (role === "admin") return "Administrator";
    if (can_log_in) return "Can log in";
    if (!invited_until) return "Has no password and no link";
    return new Date(invited_until) > new Date() ? `Invited. The link works until ${when(invited_until)}` : "Invited, but the link has ended";
}

/** Who may use the dashboard, and whose cases they see. Only for the admin: the routes under /api/people and the database check that. */
export default function PeoplePage() {
    const [list, setList] = useState<People | null>(null);
    const [email, setEmail] = useState("");
    const [chosen, setChosen] = useState<string[]>([]);
    const [fresh, setFresh] = useState<Fresh | null>(null);
    const [asked, setAsked] = useState<string | null>(null); // who may be removed, before the second click
    const [done, setDone] = useState("");
    const askNow = usePolling<People>("/api/people", setList, () => setList(null));
    const { send, sending, error } = useSend(askNow);

    async function sendFor(whom: string, url: string, body: object) {
        setDone("");
        const answer = await send(url, body);
        if (answer) setFresh({ email: whom, link: String(answer.link), ends_at: String(answer.ends_at) });
        return answer;
    }
    async function invite() {
        if (!await sendFor(email, "/api/people", { email, apps: chosen })) return;
        setEmail("");
        setChosen([]);
    }
    async function setApp({ id, email }: Person, app: string, may: boolean) {
        setDone("");
        if (await send(`/api/people/${id}/apps`, { app, may })) setDone(may ? `${email} sees the cases of ${app} now.` : `${email} no longer sees the cases of ${app}.`);
    }
    async function remove({ id, email }: Person) {
        setDone("");
        const answer = await send(`/api/people/${id}/remove`, {});
        setAsked(null);
        if (answer) setDone(`${email} is removed.`);
    }
    const putAway = useCallback(() => {
        setFresh(null);
        setDone("The link is put away. Send it only to the person it is for.");
    }, []);

    return (
        <Page title="PEOPLE" back="/" backTo="Back to the feed">
            <Section title="Invite an analyst">
                <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (email && !sending && !fresh) invite(); }}>
                    <div>
                        <label htmlFor="email" className="block mb-1">Their email</label>
                        <input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} maxLength={254} autoComplete="off" className={`w-72 max-w-full ${FIELD}`} />
                    </div>
                    <fieldset>
                        <legend className="mb-1">The apps whose cases they see, judge and lift</legend>
                        <div className="flex flex-wrap gap-x-4 gap-y-1">
                            {list?.apps.map((app) => (
                                <label key={app} className="inline-flex items-center gap-1.5">
                                    <input type="checkbox" checked={chosen.includes(app)} onChange={(e) => setChosen(e.target.checked ? [...chosen, app] : chosen.filter((other) => other !== app))} />
                                    {app}
                                </label>
                            ))}
                        </div>
                    </fieldset>
                    <button type="submit" disabled={!email || sending || !!fresh} className={GREEN}>INVITE</button>
                    <p className="text-zinc-400">No email is sent. You get a link to pass on yourself.</p>
                </form>
                <Problem text={error} />
                {fresh && (
                    <ShownOnce label={`The link for ${fresh.email}`} value={fresh.link} onGone={putAway}>
                        <strong className="text-white">The link for {fresh.email}. It is shown only now.</strong> It works once, until {when(fresh.ends_at)}. Whoever has it chooses the password, so send it only to them.
                    </ShownOnce>
                )}
                <Done text={done} />
            </Section>

            <Section title="Who may use the dashboard">
                {!list ? <p>Loading…</p> : (
                    <div className="overflow-x-auto">
                        <table className="w-full">
                            <thead className="text-zinc-400"><tr>{["Person", "State", "Apps", "Change"].map((head) => <th key={head} scope="col" className={CELL}>{head}</th>)}</tr></thead>
                            <tbody>
                                {list.people.map((person) => (
                                    <tr key={person.id} className="border-t border-zinc-800">
                                        <th scope="row" className={`${CELL} break-all`}>{person.email}</th>
                                        <td className={CELL}>{state(person)}</td>
                                        {person.role === "admin" ? <><td className={CELL}>All apps</td><td className={CELL} /></> : (
                                            <>
                                                <td className={CELL}>
                                                    {list.apps.map((app) => (
                                                        <label key={app} className="flex items-center gap-1.5">
                                                            <input type="checkbox" checked={person.apps.includes(app)} disabled={sending} onChange={(e) => setApp(person, app, e.target.checked)}
                                                                aria-label={`${app} for ${person.email}`} />
                                                            {app}
                                                        </label>
                                                    ))}
                                                    {!person.apps.length && <p className="text-amber-200">Sees nothing</p>}
                                                </td>
                                                <td className={`${CELL} space-y-2`}>
                                                    <div className="flex flex-wrap gap-2">
                                                        {!person.can_log_in && (
                                                            <button type="button" onClick={() => sendFor(person.email, `/api/people/${person.id}/link`, {})} disabled={sending || !!fresh}
                                                                aria-label={`NEW LINK for ${person.email}`} className={GREY}>NEW LINK</button>
                                                        )}
                                                        <button type="button" onClick={() => setAsked(person.id)} aria-expanded={asked === person.id} disabled={sending}
                                                            aria-label={`REMOVE ${person.email}`} className={GREY}>REMOVE</button>
                                                    </div>
                                                    {asked === person.id && (
                                                        <div className="space-y-2">
                                                            <p>They are logged out at once and can&apos;t log in again. What they did stays, with their email.</p>
                                                            <div className="flex flex-wrap gap-2">
                                                                <button type="button" onClick={() => remove(person)} disabled={sending} className={RED}>YES, REMOVE THEM</button>
                                                                <button type="button" onClick={() => setAsked(null)} disabled={sending} className={GREY}>CANCEL</button>
                                                            </div>
                                                        </div>
                                                    )}
                                                </td>
                                            </>
                                        )}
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
