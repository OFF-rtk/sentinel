import type { Metadata } from "next";
import Console from "@/components/connect/Console";
import Doc, { Words } from "@/components/connect/Doc";
import Frame from "@/components/connect/Frame";
import { afterAnswer, afterError, testQuestion } from "@/lib/docs";

export const metadata: Metadata = { title: "How to connect | Sentinel", description: "Protect the first action of your app, and try the questions with a test key." };

/** What docs/quickstart.md says, and a console to try it. Open to everybody (D-140). */
export default function ConnectPage() {
    const meanings = Object.entries(afterAnswer()).map(([word, tokens]) => [word, <Words key={word} doc="contract" tokens={tokens} />]);
    const help = Object.entries(afterError()).map(([word, tokens]) => [word, <Words key={word} doc="errors" tokens={tokens} />]);
    return (
        <Frame title="How to connect" now="quickstart">
            <Doc doc="quickstart" />
            <Console example={testQuestion()} meanings={Object.fromEntries(meanings)} help={Object.fromEntries(help)} />
        </Frame>
    );
}
