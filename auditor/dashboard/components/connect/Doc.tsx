import { Fragment } from "react";
import type { Token, Tokens } from "marked";
import { CELL, LINK } from "@/components/dashboard/apps/styles";
import { addressOf, headingsOf, placeOf, tokensOf, type DocName } from "@/lib/docs";
import Example from "./Example";

/** A doc of docs/ as a page shows it. Every text goes through React, so nothing in a doc can become HTML. A test shows every doc, and anything unknown in one is an error there. */
export default function Doc({ doc }: { doc: DocName }) {
    const parts: { heading: string; tokens: Token[] }[] = [];
    for (const token of tokensOf(doc)) {
        if (token.type === "heading") parts.push({ heading: token.text, tokens: [token] });
        else parts.at(-1)?.tokens.push(token);
    }
    const places = headingsOf(doc).filter(({ depth }) => depth === 2);
    return (
        <div className="space-y-4 text-sm leading-relaxed">
            {places.length > 0 && <nav aria-label="On this page">
                <ul className="space-y-1">
                    {places.map(({ text, tokens }) => (
                        <li key={text}><a href={`#${placeOf(text)}`} className={LINK}><Words doc={doc} tokens={tokens} /></a></li>
                    ))}
                </ul>
            </nav>}
            {parts.map(({ heading, tokens }) => <Blocks key={heading} doc={doc} tokens={tokens} under={heading.replaceAll("`", "")} />)}
        </div>
    );
}

function Blocks({ doc, tokens, under }: { doc: DocName; tokens: Token[]; under: string }) {
    return tokens.map((token, i) => <Block key={i} doc={doc} token={token} under={under} />);
}

function Block({ doc, token, under }: { doc: DocName; token: Token; under: string }) {
    switch (token.type) {
        case "space": return null;
        case "heading": {
            const { depth, text, tokens } = token as Tokens.Heading;
            if (depth === 1 && doc !== "quickstart") return null; // it is the page's own title
            const Heading = `h${Math.max(depth, 2)}` as "h2" | "h3";
            return <Heading id={placeOf(text)} className="pt-6 text-base font-bold text-white scroll-mt-2"><Words doc={doc} tokens={tokens} /></Heading>;
        }
        case "paragraph": return <p className="break-words"><Words doc={doc} tokens={token.tokens!} /></p>;
        case "text": return <Words doc={doc} tokens={token.tokens!} />;
        case "code": return <Example code={token.text} name={`Example under "${under}"`} />;
        case "list": {
            const { ordered, start, items } = token as Tokens.List;
            const inside = items.map((item, i) => <li key={i} className="space-y-2 break-words"><Blocks doc={doc} tokens={item.tokens} under={under} /></li>);
            return ordered ? <ol start={Number(start)} className="pl-6 space-y-2 list-decimal">{inside}</ol> : <ul className="pl-6 space-y-2 list-disc">{inside}</ul>;
        }
        case "table": {
            const { header, rows } = token as Tokens.Table;
            return (
                <div tabIndex={0} role="group" aria-label={`Table under "${under}"`} className="overflow-x-auto scrollbar-dark">
                    <table className="w-full min-w-lg text-xs">
                        <thead className="text-zinc-400"><tr>{header.map((cell, i) => <th key={i} scope="col" className={CELL}><Words doc={doc} tokens={cell.tokens} /></th>)}</tr></thead>
                        <tbody>
                            {rows.map((row, i) => (
                                <tr key={i} className="border-t border-zinc-800">
                                    {row.map((cell, j) => j
                                        ? <td key={j} className={CELL}><Words doc={doc} tokens={cell.tokens} /></td>
                                        : <th key={j} scope="row" className={`${CELL} font-normal`}><Words doc={doc} tokens={cell.tokens} /></th>)}
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            );
        }
        default: throw new Error(`"How to connect" can't show this part of a doc yet: ${token.type}`);
    }
}

/** The words of a line, with what is in them. */
export function Words({ doc, tokens }: { doc: DocName; tokens: Token[] }) {
    return tokens.map((token, i) => <Fragment key={i}><Word doc={doc} token={token} /></Fragment>);
}

function Word({ doc, token }: { doc: DocName; token: Token }) {
    switch (token.type) {
        case "text": return token.text;
        case "codespan": return <code className="text-green-300">{token.text}</code>;
        case "strong": return <strong className="text-white"><Words doc={doc} tokens={token.tokens!} /></strong>;
        case "em": return <em><Words doc={doc} tokens={token.tokens!} /></em>;
        case "link": return <a href={addressOf(doc, token.href)} className={LINK}><Words doc={doc} tokens={token.tokens!} /></a>;
        case "html": { // only <a id="..."></a>, a place that links lead to
            const place = /^<a id="([\w-]+)">$/.exec(token.text);
            if (place) return <span id={place[1]} />;
            if (token.text === "</a>") return null;
        }
    }
    throw new Error(`"How to connect" can't show this part of a doc yet: ${token.type} ${token.raw}`);
}
