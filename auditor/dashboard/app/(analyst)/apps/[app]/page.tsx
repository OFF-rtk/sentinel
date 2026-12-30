"use client";

import { use, useState } from "react";
import Keys from "@/components/dashboard/apps/Keys";
import LimitsForm from "@/components/dashboard/apps/LimitsForm";
import SettingsForm from "@/components/dashboard/apps/SettingsForm";
import { Page, Section, when } from "@/components/dashboard/apps/parts";
import type { AppDetails, Change } from "@/lib/apps";
import { text } from "@/lib/text";
import { usePolling } from "@/lib/usePolling";

/** A change in words. One that this page doesn't know is shown as it is stored. */
function inWords({ what, details }: Change) {
    switch (what) {
        case "app_added": return "added the app";
        case "key_added": return `made key ${text(details.key)}${details.test ? ", for tests" : ""}`;
        case "key_revoked": return `revoked key ${text(details.key)}`;
        case "settings": return `saved settings number ${text(details.number)}`;
        case "analyst_added": return `let ${text(details.person)} see its cases`;
        case "analyst_removed": return `took its cases away from ${text(details.person)}`;
        case "limits": return `changed limits: ${Object.entries(details).map(([name, change]) => `${name} ${Array.isArray(change) ? change.join(" → ") : text(change)}`).join(", ")}`;
        default: return `${what} ${text(details)}`;
    }
}

/** One app: its keys, limits and settings, and who changed them. */
export default function AppPage({ params }: { params: Promise<{ app: string }> }) {
    const { app } = use(params);
    const [details, setDetails] = useState<AppDetails | null>(null);
    const [missing, setMissing] = useState(false);
    const url = `/api/apps/${encodeURIComponent(app)}`;
    const askNow = usePolling<AppDetails>(url, setDetails, () => { setDetails(null); setMissing(true); });

    return (
        <Page title={`APP: ${app}`} back="/apps" backTo="All apps">
            {!details ? <p>{missing ? "There is no app with this name." : "Loading…"}</p> : (
                <>
                    <Keys url={url} app={app} keys={details.keys} onDone={askNow} />
                    <LimitsForm url={url} limits={details.limits} onDone={askNow} />
                    <SettingsForm url={url} settings={details.settings} onDone={askNow} />
                    <Section title="Who changed what">
                        {!details.changes.length && <p>Nothing was changed since these notes began.</p>}
                        <ul className="space-y-1">
                            {details.changes.map((change, i) => (
                                <li key={details.changes.length - i} className="break-words">
                                    <span className="text-zinc-400">{when(change.at)}</span> <strong className="text-zinc-100">{change.analyst ?? "A command on the server"}</strong> {inWords(change)}
                                </li>
                            ))}
                        </ul>
                        {details.changes.length === 100 && <p className="text-zinc-400">The newest 100. Older ones are in the database.</p>}
                    </Section>
                </>
            )}
        </Page>
    );
}
