"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import { Done, FIELD, GREEN, Problem } from "@/components/dashboard/apps/parts";
import { authClient } from "@/lib/authClient";

const SHORTEST = 12; // as in lib/people.ts, which checks it

const onChange = (tell: () => void) => {
    window.addEventListener("hashchange", tell);
    return () => window.removeEventListener("hashchange", tell);
};
const secretNow = () => window.location.hash.slice(1);

/**
 * Where the link of an invitation leads: the person chooses a password, once. The link's secret is after the "#".
 * A browser doesn't load the page again when only that part changes, so another link in the same tab starts a new form (`key`).
 */
export default function InvitationPage() {
    const secret = useSyncExternalStore(onChange, secretNow, () => null); // null on the server, which never gets it
    return (
        <main className="min-h-screen bg-black font-mono text-sm text-zinc-300 flex items-center justify-center p-4">
            <div className="w-full max-w-md space-y-4">
                <h1 className="text-2xl font-bold tracking-tighter text-white">SENTINEL <span className="text-green-500">AUDITOR</span></h1>
                {secret === null ? <Done text="Loading…" /> : <Invitation key={secret} token={secret} />}
            </div>
        </main>
    );
}

function Invitation({ token }: { token: string }) {
    const router = useRouter();
    const [who, setWho] = useState<{ email: string; apps: string[] } | null>(null);
    const [over, setOver] = useState(false);
    const [password, setPassword] = useState("");
    const [again, setAgain] = useState("");
    const [sending, setSending] = useState(false);
    const [problem, setProblem] = useState("");

    const ask = (body: object) => fetch("/api/invitation", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

    useEffect(() => {
        ask({ token }).then(async (answer) => {
            if (!answer.ok) return setOver(true);
            setWho(await answer.json());
        }).catch(() => setProblem("The server didn't answer. Load this page again."));
    }, [token]);

    async function save() {
        if (password.length < SHORTEST) return setProblem(`Take at least ${SHORTEST} characters.`);
        if (password !== again) return setProblem("The two passwords are not the same.");
        setSending(true);
        setProblem("");
        try {
            const answer = await ask({ token, password });
            if (answer.status === 404) return setOver(true);
            if (!answer.ok) return setProblem("That didn't work. Nothing was saved.");
            await authClient.signOut().catch(() => {}); // somebody else may be logged in here, such as the admin who tries the link
            if (secretNow() === token) router.replace("/login"); // else another link was opened meanwhile, and its form stays
        } catch {
            setProblem("The server didn't answer. Maybe it was saved: try to log in.");
        } finally {
            setSending(false);
        }
    }

    return (
        <>
            {over && <p>This link doesn&apos;t work. It was used, has ended, or there is a newer one. Ask whoever sent it for another.</p>}
            {!over && !who && !problem && <Done text="Loading…" />}
            {!over && who && (
                <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (!sending) save(); }}>
                    <p>This invitation is for <strong className="text-white break-all">{who.email}</strong>. {who.apps.length ? `You will see the cases of ${who.apps.join(", ")}.` : "No app is assigned to you yet."} Choose a password.</p>
                    <input type="email" value={who.email} readOnly hidden autoComplete="username" />
                    {([["password", "Password, at least 12 characters", password, setPassword], ["again", "The same again", again, setAgain]] as const).map(([id, label, value, set]) => (
                        <div key={id}>
                            <label htmlFor={id} className="block mb-1">{label}</label>
                            <input id={id} type="password" value={value} onChange={(e) => set(e.target.value)} maxLength={128} autoComplete="new-password" className={`w-full ${FIELD}`} />
                        </div>
                    ))}
                    <button type="submit" disabled={!password || !again || sending} className={GREEN}>SAVE AND LOG IN</button>
                </form>
            )}
            <Problem text={over ? "" : problem} />
        </>
    );
}
