import { Page } from "@/components/dashboard/apps/parts";
import { LINK } from "@/components/dashboard/apps/styles";
import { DOCS, type DocName } from "@/lib/docs";

const PAGES = Object.entries(DOCS).flatMap(([doc, { address, name }]) => doc === "quickstart" ? [[doc, address, name], ["console", "/connect#console", "Try it"]] : [[doc, address, name]]);

/** What the pages of "How to connect" have in common. */
export default function Frame({ title, now, children }: { title: string; now: DocName; children: React.ReactNode }) {
    return (
        <Page title={title} back="/welcome" backTo="Sentinel">
            <nav aria-label="How to connect">
                <ul className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
                    {PAGES.map(([doc, address, name]) => <li key={doc}><a href={address} aria-current={doc === now ? "page" : undefined} className={doc === now ? `${LINK} font-bold text-white` : LINK}>{name}</a></li>)}
                </ul>
            </nav>
            {children}
        </Page>
    );
}
