import type { Metadata } from "next";
import { Schibsted_Grotesk } from "next/font/google";
import Link from "next/link";
import { testQuestion } from "@/lib/docs";
import measured from "@/lib/measured.json";
import css from "./welcome.module.css";

const font = Schibsted_Grotesk({ subsets: ["latin"], variable: "--font-landing" });

export const metadata: Metadata = { title: "Sentinel | Same password, different hands", description: "Sentinel looks at how somebody types and moves the mouse, and at their device and place. Your app asks it before anything important happens." };

const REPO = "https://github.com/OFF-rtk/sentinel";
type Name = keyof typeof measured.numbers;

/** The one way a number gets onto this page: from the table in attacks/security/RESULT.md (D-151). */
const Num = ({ name }: { name: Name }) => <strong data-number={name}>{measured.numbers[name].number}</strong>;
const counts = (name: Name) => measured.numbers[name].number.split(" of ").map(Number);

/** When and on which commit something was measured, and what came out. */
function Source({ names, children }: { names: [Name, ...Name[]]; children: string }) {
    const { commit, day, from } = measured.numbers[names[0]];
    return (
        <p data-source={names.join(" ")} className={css.source}>
            Measured on {day}, commit <a href={`${REPO}/commit/${commit}`}><code>{commit}</code></a>. <a href={`${REPO}/${from.endsWith("/") ? "tree" : "blob"}/main/${from}`}>{children}</a>
        </p>
    );
}

/** One mark for each thing that was counted. The number beside it says the same. */
function Marks({ filled, all, className }: { filled: number; all: number; className: string }) {
    return <span aria-hidden className={`${css.marks} ${className}`}>{Array.from({ length: all }, (_, i) => <i key={i} className={i < filled ? css.filled : undefined} />)}</span>;
}

/** An example we made up: when each key goes down and up, in milliseconds. */
const SPAN = 2000;
const TYPED = [
    { who: "The owner", className: css.owner, times: [[0, 90], [130, 200], [250, 330], [360, 450], [540, 640], [680, 750], [800, 900], [960, 1050]] },
    { who: "Somebody else", className: css.other, times: [[0, 170], [330, 470], [560, 740], [900, 1050], [1180, 1360], [1430, 1560], [1640, 1800], [1860, 2000]] },
];

function Rhythm() {
    return (
        <figure className={css.rhythm}>
            {TYPED.map(({ who, className, times }) => (
                <div key={who} className={className}>
                    <p className={css.who}>{who}</p>
                    <div className={css.word} role="img" aria-label={`${who} types the word withdraw`}>
                        {times.map(([down, up], i) => (
                            <span key={i} style={{ left: `${down / SPAN * 100}%`, width: `${(up - down) / SPAN * 100}%` }}>
                                <b>{"withdraw"[i]}</b>
                                <i data-key style={{ animationDelay: `${down}ms`, animationDuration: `${up - down}ms` }} />
                            </span>
                        ))}
                    </div>
                </div>
            ))}
            <figcaption>An example we made up. Each bar is one key, from press to release. Sentinel gets the bars. The letters stay in the page.</figcaption>
        </figure>
    );
}

/** Everything that can change an answer: the contract's `reasons` and `missing`. A test compares them (docs/api/README.md). */
const LOOKS = [
    ["Mouse", "Did it move as no hand does, or unlike a hand?"],
    ["Device", "Has the owner proven that this device is theirs?"],
    ["Typing", "Does the typing fit the owner's, once Sentinel has seen enough of it?"],
    ["Place", "Roughly where is the network address? Is that too far from the last place for the time in between? A VPN can look the same. Only with the free location file, which a new Sentinel doesn't have yet."],
    ["What happened before", "Was this session, or somebody on this device, blocked before? Has too much gone wrong in this session?"],
    ["What is missing", "Did the timing arrive, and could it be read?"],
];

const ANSWERS = [
    ["Allow", css.allow, "Your app goes on."],
    ["Challenge", css.challenge, "Your app asks for one more proof, such as a code, and then asks Sentinel again."],
    ["Block", css.block, "Your app doesn't do it, and the session stays blocked for a while. A person can lift the block."],
    ["No answer", css.none, "Never counts as an allow. Your app follows the rule you set for this action."],
];

/** The public first page (US10, FR-023). It needs no login and no script, and reads nothing from the database. Its look and words: DESIGN.md. */
export default function WelcomePage() {
    const [strangersBefore, accounts] = counts("stranger_before"), [strangersNow] = counts("stranger_now"), [owners] = counts("owner_now");
    const [closed, holes] = counts("holes_closed");
    return (
        <div className={`${font.variable} ${css.page}`}>
            <a href="#content" className={css.skip}>Skip to the content</a>
            <header className={css.field}>
                <div className={`${css.wide} ${css.top}`}>
                    <p className={css.name}>Sentinel</p>
                    <nav aria-label="Main">
                        <Link href="/connect">How to connect</Link>
                        <Link href="/login">Log in</Link>
                    </nav>
                </div>
            </header>

            <main id="content" tabIndex={-1}>
                <div className={css.field}><div className={`${css.wide} ${css.opening}`}>
                    <h1>Same password, different hands</h1>
                    <div className={css.offer}>
                        <p>A stolen password is still the right password. Sentinel also looks at how somebody types and moves the mouse, and at their device and place. Your app asks it before anything important happens, such as a withdrawal.</p>
                        <p className={css.actions}>
                            <Link href="/connect" className={css.button}>Connect your app</Link>
                            <a href="#measured">See what we measured</a>
                        </p>
                    </div>
                    <Rhythm />
                </div></div>

                <section className={`${css.wide} ${css.split}`} aria-labelledby="why">
                    <h2 id="why">Why the right password isn&apos;t enough</h2>
                    <div className={css.text}>
                        <p className={css.large}>In 2022, attackers took passwords that had leaked from other websites and tried them at a betting site. Whoever used one password everywhere was open to them, and some of those accounts were emptied.</p>
                        <p>The login did its job each time, because the password was right. We plan to rebuild that attack and measure Sentinel against it. That hasn&apos;t happened yet, so we have no result to show for it. <a href={`${REPO}/blob/main/docs/case-study-draftkings-2022.md`}>Read the case study and its sources</a></p>
                    </div>
                </section>

                <section className={`${css.wide} ${css.how}`} aria-labelledby="how">
                    <h2 id="how">How it decides</h2>
                    <ol className={css.steps}>
                        <li>
                            <h3>Your page notes the timing</h3>
                            <p>Our script notes when a key goes down and up, whether it is a letter, a digit or another kind, and where the mouse goes. What somebody types is never sent, and in a password field not even the kind of key. One exception: when Sentinel asks them to copy a sentence, the characters that match it are sent, compared and forgotten.</p>
                        </li>
                        <li>
                            <h3>Your server asks before the action</h3>
                            <p>It passes the timing on and says who wants to do what. It also sends the visitor&apos;s network address, the name of their browser and a number for their device. Sentinel keeps these three in its record, where the people who look at cases can read them. The page itself never talks to Sentinel.</p>
                        </li>
                        <li>
                            <h3>Sentinel looks at all of this</h3>
                            <dl className={css.answers}>
                                {LOOKS.map(([what, asks]) => <div key={what}><dt>{what}</dt><dd>{asks}</dd></div>)}
                            </dl>
                        </li>
                        <li>
                            <h3>Your app gets one of three answers</h3>
                            <dl className={css.answers}>
                                {ANSWERS.map(([answer, className, then]) => <div key={answer}><dt className={className}>{answer}</dt><dd>{then}</dd></div>)}
                            </dl>
                        </li>
                    </ol>
                    <div className={css.question}>
                        <h3>What your server sends</h3>
                        <p>This is the example from our docs, with a test key. <code>test_answer</code> is the answer you want to see.</p>
                        <pre tabIndex={0} role="group" aria-label="Example of a question"><code>{`POST /v1/decisions\n\n${JSON.stringify(testQuestion(), null, 2)}`}</code></pre>
                        <p className={css.alone}><Link href="/connect#console">Send it from your browser</Link></p>
                        <p>Fixed limits decide. One of the things they look at comes from a model that learns: how unusual the typing is for this owner. When it stays unusual for long enough, the limits ask for proof. Typing alone never blocks.</p>
                        <p>An AI model can write a recommendation about a case afterwards, for the person who looks at it. It can&apos;t change a block.</p>
                    </div>
                </section>

                <section id="measured" className={`${css.wide} ${css.measured}`} aria-labelledby="results">
                    <div className={css.split}>
                        <h2 id="results">What we measured</h2>
                        <p className={`${css.text} ${css.large}`}>We attacked our own copy of Sentinel, fixed what we found, and attacked it again.</p>
                    </div>

                    <div className={css.takeover}>
                        <h3>A stranger is logged in as the owner on the stranger&apos;s own device, first opens <Num name="harmless_questions" /> harmless pages, and then asks for a withdrawal</h3>
                        <dl>
                            <div><dt>Stranger, before the fixes</dt><dd><Marks filled={strangersBefore} all={accounts} className={css.other} /><span>allowed on <Num name="stranger_before" /> test accounts</span></dd><dd><Source names={["stranger_before", "stranger_first", "harmless_questions"]}>Raw output</Source></dd></div>
                            <div><dt>Stranger, after the fixes</dt><dd><Marks filled={strangersNow} all={accounts} className={css.other} /><span>allowed on <Num name="stranger_now" /></span></dd><dd><Source names={["stranger_now"]}>Raw output</Source></dd></div>
                            <div><dt>Owner on their own device, after the fixes</dt><dd><Marks filled={owners} all={accounts} className={css.owner} /><span>allowed on <Num name="owner_now" /></span></dd><dd><Source names={["owner_now"]}>Raw output</Source></dd></div>
                        </dl>
                        <p>Before the fixes, too, a stranger who asked for the withdrawal straight away was asked for proof, on <Num name="stranger_first" /> accounts. The harmless pages were the way around it.</p>
                        <p>A rule made the difference here, and not the typing: a device counts as the owner&apos;s only after your app&apos;s own second proof, such as a code. If your app has no second proof, or the stranger gets the code too, this result doesn&apos;t cover you.</p>
                    </div>

                    <div className={css.results}>
                        <div className={css.holes}>
                            <h3><Num name="holes_closed" /> holes in the study are closed</h3>
                            <Marks filled={closed} all={holes} className={css.owner} />
                            <p>Closed means that the attack we tried no longer works. The other ones are harder to use, but still open. They are listed below.</p>
                            <Source names={["holes_closed"]}>Every hole, one by one</Source>
                        </div>
                        <div>
                            <h3>In <Num name="study_passed" /> attack tests Sentinel did what it should</h3>
                            <p>A test passes when the attack fails, or when somebody honest is still served. This is the newest run of <a href={`${REPO}/blob/main/attacks/security/RESULT.md`}>the whole study</a>.</p>
                            <Source names={["study_passed"]}>Raw output of every test</Source>
                        </div>
                        {measured.failed.length > 0 && <div>
                            <h3>What went wrong in the others</h3>
                            <p>Each time Sentinel refused somebody whom the test expected it to serve. None of them let a stranger in.</p>
                            <ul className={css.failed}>{measured.failed.map(({ test, says }) => <li key={test}>{says}</li>)}</ul>
                        </div>}
                    </div>
                </section>

                <section className={css.open} aria-labelledby="open">
                    <div className={css.wide}>
                        <h2 id="open">What isn&apos;t solved yet</h2>
                        <div className={css.unknown}>
                            <p>Sentinel has <strong>no real users</strong> yet.</p>
                            <p>Every number here comes from <strong>one laptop</strong>, and most of the typing was made up.</p>
                            <p>We don&apos;t know how often it would challenge or block the right person <strong>by mistake</strong>.</p>
                            <p>We haven&apos;t shown that it can tell two people apart <strong>by their typing alone</strong>.</p>
                        </div>
                        <h3><Num name="holes_harder" /> holes in the study are harder to use, but not closed</h3>
                        <ul>{measured.open.map(({ hole, says }) => <li key={hole}>{says}</li>)}</ul>
                        <Source names={["holes_harder"]}>What we tried, and what is left</Source>
                        <p className={css.source}>What we found since then is in the <a href={`${REPO}/blob/main/docs/journal/problems.md`}>list of problems</a>.</p>
                    </div>
                </section>

                <section className={`${css.wide} ${css.split} ${css.start}`} aria-labelledby="start">
                    <h2 id="start">Put it in front of one action</h2>
                    <div className={css.text}>
                        <p className={css.large}>Sentinel runs on your own computer with Docker. There is no account to make: whoever runs it adds your app and gives you the keys.</p>
                        <ul className={css.ways}>
                            <li><Link href="/connect" className={css.button}>Follow the quickstart</Link></li>
                            <li><Link href="/connect#console">Try it with a test key</Link></li>
                            <li><a href={REPO}>Read the code on GitHub</a></li>
                        </ul>
                        <p>Do you look at cases for an app? <Link href="/login">Log in</Link></p>
                    </div>
                </section>
            </main>
        </div>
    );
}
