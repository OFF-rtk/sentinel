# The look and the words of the landing page

A proposal by the agent of issue 61 for `/welcome`, and for the later redesign of the other pages (D-054, D-152). The developer hasn't confirmed it. The values are in [`app/welcome/welcome.module.css`](app/welcome/welcome.module.css).

**The idea**: the same word typed twice, drawn as time. It shows what Sentinel looks at, and what it doesn't get: the bars go to Sentinel, the letters stay in the page. Everything else on the page is quiet.

**Who reads it, and where**: a developer with five minutes at a desk in daylight, and somebody not technical who opened a link on a phone. So the page is light, and only the opening and "What isn't solved yet" are dark. These two are what a reader should remember.

## Colours
| Name | Value | For |
|---|---|---|
| `--pine` | `#0e4a3d` | The two dark areas, buttons, links. It keeps the green of the dashboard, without the glow |
| `--ground`, `--sheet` | `#eef3f0`, `#fbfdfc` | The page; code and text on pine |
| `--ink`, `--quiet` | `#10241e`, `#47605a` | Text; sources |
| `--owner` | `#17795c`, on pine `#86e3ba` | The owner, allow, closed |
| `--other` | `#b4470c`, on pine `#ffa263` | The stranger, block |
| `--wait` | `#805300` | Challenge |

A colour never says something alone: a word or a number stands beside it. In high contrast the browser takes the colours away; the marks and bars are then drawn in the text's colour. Every text has a contrast of at least 4.7 to 1 (counted in Chromium; 4.5 is the usual minimum).

## Type
- **Schibsted Grotesk** for everything, made for a newspaper group: plain, and wide enough to read on a phone. Weight and size make the order: 800 for the title, 750 and 700 for headings, 400 for text.
- **Geist Mono**, which the dashboard has already, for code and commits only.
- Text 17 px, leading sentences 21 px, the title 44 to 96 px with the width of the window. Lines of at most 42 rem.

- With letters twice as big the title grows too, but only so far that its longest word still fits a phone. The columns are counted in letters, so big letters get fewer columns.
- All three fonts are under the SIL Open Font License 1.1, which allows this use: [public/font-licences.txt](public/font-licences.txt), open to everybody who gets the fonts.

## Spacing
A column of at most 75 rem, 20 px from the edge on a phone. 56 to 104 px between sections, 20 to 32 px between groups, 8 to 12 px inside one. Two columns from 768 or 992 px on. Lines only between the rows of a comparison. No boxes, except around code.

## Movement
Once, in the opening: each bar grows in the time its key was down, so both words are typed at their real speed. It is CSS, two seconds long, and stands still with "reduce motion". Buttons give a little when pressed. Nothing moves while scrolling.

## Tone
- Plain words and short sentences. "Hole", not "vulnerability". "Somebody else", not "threat actor".
- Say what happened, with the number, the day and the commit. Then say what it doesn't show, in the same place and size.
- "We don't know" is a full answer. No promise, no praise, no urgency.
- Buttons name what comes next: "Follow the quickstart".

## Rejected
- **The dashboard's look today** (black, bright green, monospace, capitals, glow): it looks like a film about hackers, is tiring to read, and says nothing about what Sentinel does.
- **The usual product page**: three cards with icons, big numbers in a row, logos, quotes. We have no customers, and a big number without its limits is what this page must not do.
- **Cream paper with a serif, or purple gradients**: seen everywhere, and without a reason here.
- **Pictures of locks, shields or people in hoods**: they show fear, not how it works.
- **A field where visitors type and see their own bars**: it shows the idea best, but it needs scripts and care about what is typed. A thought for the redesign.
- **A dark version**: two sets of colours to keep right, for a page that is read once.

## How the design skills were used
One led at a time, so that they didn't pull in different directions: `impeccable` for the look and its list of habits to avoid, `design-taste-frontend` for the kind of opening (one word as the picture), `emil-design-eng` for movement, `taste-copywriting` and then `humanizer` for the words.
Not followed: at least eight sections (`design-taste-frontend`), because a reader has five minutes; and the vote on three looks (`impeccable`), because the developer asked not to be waited for.
