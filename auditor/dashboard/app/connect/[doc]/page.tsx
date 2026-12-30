import type { Metadata } from "next";
import { notFound } from "next/navigation";
import Doc from "@/components/connect/Doc";
import Frame from "@/components/connect/Frame";
import { DOCS, headingsOf, isDoc } from "@/lib/docs";

type Props = { params: Promise<{ doc: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
    const { doc } = await params;
    return { title: `${isDoc(doc) ? DOCS[doc].name : "How to connect"} | Sentinel` };
}

/** The contract, its settings and its errors, as docs/api/ says them. */
export default async function DocPage({ params }: Props) {
    const { doc } = await params;
    if (!isDoc(doc)) notFound();
    return <Frame title={headingsOf(doc)[0].text.replaceAll("`", "")} now={doc}><Doc doc={doc} /></Frame>;
}
