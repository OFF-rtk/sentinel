"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { FIELD, GREEN, GREY, LINK, Problem, Section } from "@/components/dashboard/apps/parts";
import { asText, fromText } from "@/lib/settings";
import { looksLikeTestKey } from "@/lib/testKey";
import Example from "./Example";

const ANSWERS = ["allow", "challenge", "block"];

const LOOKS = "A test key starts with sentinel_test_ and has 43 more characters, with nothing before or after it. Step 1 above makes one.";
const NO_TEST_KEY = `This is no test key. It wasn't sent, and is taken out of the field. ${LOOKS} A real key belongs on your app's server only.`;
const NO_TEST_ANSWER = "The question needs a \"test_answer\": \"allow\", \"challenge\" or \"block\". The console sends none without it, because only a test key may ask for its answer.";
/** What our own server says no to, before or after the engine is asked. */
const ERRORS: Record<string, string> = {
    no_test_key: `Sentinel doesn't take this for a test key, so it is taken out of the field. ${LOOKS} A real key belongs on your app's server only.`,
    no_test_answer: NO_TEST_ANSWER,
    too_many_tries: "Too many questions. Wait 10 seconds, then send it again. Until a key has worked once, everybody shares 10 tries.",
    engine_away: "Sentinel gave no answer. Is it running? At the top of its repo: docker compose up --wait",
    too_large: "This question is too large, or nested too deep. At most 100 KB fit.",
    other_page: "This page was opened at an address that Sentinel doesn't know. Open it at the address of the dashboard.",
};

const isQuestion = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null && !Array.isArray(value);

/** As an app's server sends it. The key is a variable of the terminal, the same as in the quickstart. */
const asCommand = (question: unknown) => `curl -sS http://127.0.0.1:8100/v1/decisions \\
  -H "Authorization: Bearer $SENTINEL_KEY" \\
  -H "Content-Type: application/json" \\
  -d '${asText(question).replaceAll("'", "'\\''")}'`;

type Result = { to: string; status: number; answer: { decision?: string; error?: { word?: string } } };

/**
 * Asks the engine with a test key, through our own server (lib/console.ts). `meanings` and `help` say what to do after an answer and an error, in the words of the contract.
 * The key is only in the field: not in React's state, no attribute, no name that a form could send. A field for passwords would make the browser offer to keep it.
 */
export default function Console({ example, meanings, help }: { example: Record<string, unknown>; meanings: Record<string, ReactNode>; help: Record<string, ReactNode> }) {
    const key = useRef<HTMLInputElement>(null);
    const [text, setText] = useState(() => asText({ ...example, test_answer: ANSWERS[0] }));
    const [sending, setSending] = useState(false);
    const [problem, setProblem] = useState("");
    const [result, setResult] = useState<Result | null>(null);
    const question = fromText(text);

    useEffect(() => {
        // A browser can keep a page as it was, and show it again with "back"
        const forget = () => { if (key.current) key.current.value = ""; };
        window.addEventListener("pagehide", forget);
        return () => window.removeEventListener("pagehide", forget);
    }, []);

    function write(next: string) {
        setText(next);
        setResult(null);
        setProblem("");
    }

    async function send() {
        const given = key.current!.value.trim();
        setResult(null);
        if (!looksLikeTestKey(given)) {
            key.current!.value = ""; // whatever it is, it may be a real key: they don't all look alike
            return setProblem(given ? NO_TEST_KEY : `Paste a test key first. ${LOOKS}`);
        }
        if (!isQuestion(question)) return setProblem("The question isn't JSON yet. Look for a missing quote or comma, or load an example.");
        if (typeof question.test_answer !== "string") return setProblem(NO_TEST_ANSWER);
        setSending(true);
        setProblem("");
        try {
            const reply = await fetch("/api/console", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ key: given, question }) });
            const said = await reply.json();
            if (reply.ok) setResult({ to: text, ...said });
            else {
                if (said.error === "no_test_key" && key.current) key.current.value = "";
                setProblem(ERRORS[said.error] ?? "That didn't work. Send it again.");
            }
        } catch {
            setProblem("The dashboard's server didn't answer. Send it again.");
        } finally {
            setSending(false);
        }
    }

    const shown = result?.to === text ? result : null; // the question may have been changed while it was on its way
    const { decision, error } = shown?.answer ?? {};
    const todo = decision ? meanings[decision] : error?.word ? help[error.word] : null;
    return (
        <div id="console"><Section title="Try it here">
            <div className="space-y-4 text-sm leading-relaxed">
                <p>Ask Sentinel a question with a <strong className="text-white">test key</strong>. It gives the answer you ask for, and keeps nothing. You need a test key (step 1) and your settings loaded (the end of step 3), because the question is about an action in them.</p>
                <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); if (!sending) send(); }}>
                    <div>
                        <label htmlFor="console-key" className="block mb-1">Test key</label>
                        <input id="console-key" ref={key} type="text" autoComplete="off" autoCapitalize="none" spellCheck={false} aria-describedby="console-key-help" className={`w-full [-webkit-text-security:disc] ${FIELD}`} />
                        <p id="console-key-help" className="mt-1 text-xs text-zinc-400">It stays in this field until you leave or reload the page, and goes along with each question you send. Sentinel writes it down nowhere. Never a real key.</p>
                    </div>
                    <div role="group" aria-label="Examples" className="flex flex-wrap items-center gap-2">
                        <span>Ask for:</span>
                        {ANSWERS.map((answer) => <button key={answer} type="button" aria-pressed={isQuestion(question) && question.test_answer === answer} onClick={() => write(asText({ ...example, test_answer: answer }))} className={`${GREY} aria-pressed:bg-green-950 aria-pressed:text-green-300`}>{answer}</button>)}
                    </div>
                    <div>
                        <label htmlFor="console-question" className="block mb-1">Question</label>
                        <textarea id="console-question" value={text} onChange={(e) => write(e.target.value)} rows={14} spellCheck={false} autoComplete="off" className={`w-full text-xs ${FIELD}`} />
                    </div>
                    <button type="submit" disabled={sending} className={GREEN}>SEND</button>
                </form>
                <Problem text={problem} />
                <div role="status" className="space-y-2">
                    {sending && <p>Asking…</p>}
                    {shown && (
                        <>
                            <h3 className="font-bold text-white">The answer: {shown.status}</h3>
                            <Example name="The answer" code={asText(shown.answer)} />
                            {todo && <p><strong className="text-white">{decision ? "What your app does:" : "What to do:"}</strong> {todo}</p>}
                            {error?.word && help[error.word] && <p><a href={`/connect/errors#${error.word}`} className={LINK}>More about {error.word}</a></p>}
                        </>
                    )}
                </div>
                {isQuestion(question) && (
                    <div className="space-y-2">
                        <h3 className="font-bold text-white">The same question from your app&apos;s server</h3>
                        <p>In place of <code className="text-green-300">$SENTINEL_KEY</code> comes the key. Read it into the terminal as in step 4, and this works as it stands.</p>
                        <Example name="The question as a command" code={asCommand(question)} />
                    </div>
                )}
            </div>
        </Section></div>
    );
}
