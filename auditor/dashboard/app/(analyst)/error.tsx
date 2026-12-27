"use client";

/** Takes the place of a page that failed while it was drawn. The details are in the browser's console. */
export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="h-screen bg-black font-mono text-sm text-zinc-300 flex flex-col items-center justify-center gap-4 p-4">
      <h1 className="text-lg font-bold text-white">This page can&apos;t be shown</h1>
      <p>Something in it could not be drawn. The record itself is safe.</p>
      <div className="flex gap-6">
        <button onClick={reset} className="text-green-500 underline cursor-pointer">Try again</button>
        {/* Not a <Link>: a full load starts fresh */}
        {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
        <a href="/" className="text-green-500 underline">Back to the feed</a>
      </div>
    </main>
  );
}
