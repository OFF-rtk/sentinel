"use client";

import { useState } from "react";
import { Done, FIELD, GREEN, GREY, Problem, Section, when } from "./parts";
import { useSend } from "./useSend";
import type { AppDetails } from "@/lib/apps";
import { actionsIn, asText, EXAMPLE, fromText, STRICTNESS, withStrictness } from "@/lib/settings";
import { text as shown } from "@/lib/text";

/**
 * What each action of an app needs. The text holds everything; a menu changes one word in it. So a setting that this page doesn't know is
 * shown and kept, and whether the settings are right is said by the database alone (D-116).
 */
export default function SettingsForm({ url, settings, onDone }: { url: string; settings: AppDetails["settings"]; onDone: () => void }) {
    const number = settings?.number ?? null;
    const [draft, setDraft] = useState<{ text: string; basedOn: number | null } | null>(null);
    const [done, setDone] = useState("");
    const { send, sending, error, forget } = useSend(onDone);

    const text = draft?.text ?? asText(settings?.settings ?? EXAMPLE);
    const given = fromText(text);
    const basedOn = draft ? draft.basedOn : number;
    const outdated = basedOn !== number;
    const write = (text: string) => setDraft({ text, basedOn });

    async function save() {
        setDone("");
        const answer = await send(`${url}/settings`, { settings: given, based_on: basedOn });
        if (!answer) return;
        setDraft(null);
        setDone(`Saved as number ${answer.number}. They count within 60 seconds.`);
    }

    return (
        <Section title="What each action needs">
            <p>{settings ? `Settings number ${settings.number}, from ${when(settings.created_at)}.` : "This app has no settings yet. Below is an example to start from: nothing of it counts until you save it."}{" "}
                An action that isn&apos;t listed is refused. What the words mean: docs/api/settings.md.</p>
            <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (given !== null && !sending && !outdated) save(); }}>
                <fieldset>
                    <legend className="mb-2">How strict, for each action</legend>
                    <div className="flex flex-wrap gap-4">
                        {actionsIn(given).map(([action, rules], i) => {
                            const now = shown(rules.strictness);
                            return (
                                <div key={action}>
                                    <label htmlFor={`strictness-${i}`} className="block mb-1 break-all">{action}</label>
                                    <select id={`strictness-${i}`} value={now} onChange={(e) => write(asText(withStrictness(given, action, e.target.value)))} className={FIELD}>
                                        {!STRICTNESS.includes(now) && <option value={now}>{now || "not set"}</option>}
                                        {STRICTNESS.map((word) => <option key={word}>{word}</option>)}
                                    </select>
                                </div>
                            );
                        })}
                    </div>
                </fieldset>
                <div>
                    <label htmlFor="settings" className="block mb-1">All settings, as JSON: add an action here, or change its proofs</label>
                    <textarea id="settings" value={text} onChange={(e) => write(e.target.value)} rows={Math.min(30, text.split("\n").length + 1)} spellCheck={false}
                        aria-describedby="settings-state" aria-invalid={given === null} className={`w-full ${FIELD}`} />
                    <p id="settings-state" className="text-amber-200">{given === null && "This is no JSON yet: a quote, a comma or a bracket may be missing."}</p>
                </div>
                {outdated && <p role="status" className="text-amber-200">Somebody else saved settings since you began, so yours can&apos;t be saved over them. Copy what you need, drop your changes, and begin again from the new ones.</p>}
                <div className="flex flex-wrap gap-2">
                    <button type="submit" disabled={given === null || sending || outdated || (!draft && !!settings)} className={GREEN}>SAVE SETTINGS</button>
                    {draft && <button type="button" onClick={() => { setDraft(null); forget(); }} disabled={sending} className={GREY}>DROP MY CHANGES</button>}
                </div>
            </form>
            <Problem text={error} />
            <Done text={done} />
        </Section>
    );
}
