/**
 * What a browser may load for a page of the dashboard: our own files, and nothing from another website (issue 67, P-127). The one place for this rule.
 * next.config.ts sends it for every path, without a number, so there no script inside a page runs. For pages proxy.ts sends it again with the number of
 * this one page, which Next.js puts on its own scripts; that header takes the first one's place.
 */
export const contentRule = (number?: string) => [
  "default-src 'self'", // fonts, pictures, data, frames, and whatever comes later
  // "next dev" builds code from texts to show errors. The built dashboard never does
  `script-src 'self'${number ? ` 'nonce-${number}'` : ""}${process.env.NODE_ENV === "development" ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'", // the globe, the graph and the animations write styles into the page. A style can't run anything
  "object-src 'none'",
  "base-uri 'none'", // else a <base> could lead our own short addresses to another website
  "form-action 'self'",
  "frame-ancestors 'none'", // nobody may show the dashboard in a frame (P-128)
].join("; ");
