"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { KeyRound, LogOut, Users } from "lucide-react";
import { useIsAdmin } from "@/components/auth/Admin";
import { authClient } from "@/lib/authClient";
import { usePolling } from "@/lib/usePolling";
import type { LogEntry } from "@/lib/records";
import { number } from "@/lib/text";
import LogFeed from "@/components/dashboard/LogFeed";
import OnlyIfItWorks from "@/components/dashboard/OnlyIfItWorks";

const HoloGlobe = dynamic(() => import("@/components/dashboard/HoloGlobe"), {
  ssr: false,
  loading: () => <div className="text-green-500 font-mono p-10">LOADING MODULE...</div>
});

/** Two lists that look the same on the page. The globe starts over with every new list. */
const same = (a: LogEntry[], b: LogEntry[]) =>
  a.length === b.length && a[0]?.total === b[0]?.total && a.every((log, i) => log.event_id === b[i].event_id && log.review?.outcome === b[i].review?.outcome);

export default function Home() {
  const router = useRouter();
  const isAdmin = useIsAdmin();
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [never, setNever] = useState(0); // allowed actions that ended without a review
  const [waiting, setWaiting] = useState(false); // only the cases that wait for a person

  const handleSignOut = async () => {
    await authClient.signOut();
    router.push("/login");
    router.refresh();
  };

  // Without a new record the list stays the same object, so the globe doesn't start over
  usePolling<LogEntry[]>(waiting ? "/api/logs?waiting=1" : "/api/logs", (newest) => {
    setLogs((shown) => same(shown, newest) ? shown : newest);
  }, () => setLogs([]));
  usePolling<{ count: number }>("/api/unreviewed", ({ count }) => setNever(count), () => setNever(0), 60_000); // the job that ends them runs once an hour

  const activeThreats = logs.filter(l => number(l.payload.sentinel_analysis?.risk_score) > 0.5).length;

  return (
    <main className="flex h-screen flex-col bg-black font-mono text-green-500 overflow-hidden">

      <header className="w-full p-4 border-b border-green-900/30 flex justify-between items-center bg-black/80 backdrop-blur z-50 flex-shrink-0">
        <div>
          <h1 className="text-2xl font-bold tracking-tighter text-white">SENTINEL <span className="text-green-500">AUDITOR</span></h1>
          <p className="text-xs text-zinc-500">REAL-TIME THREAT MONITORING // V1.0</p>
        </div>
        <div className="flex gap-4 text-xs items-center">
          <div className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-green-500 animate-pulse"></span>
            SYSTEM ONLINE
          </div>
          <div className="flex items-center gap-2">
            <span className="text-zinc-500">ACTIVE THREATS:</span>
            <span className="text-red-500 font-bold">{activeThreats}</span>
          </div>
          {isAdmin && ([["/apps", "APPS", KeyRound], ["/people", "PEOPLE", Users]] as const).map(([href, name, Icon]) => (
            <Link key={href} href={href} className="flex items-center gap-1.5 px-3 py-1.5 rounded border border-zinc-700 hover:border-green-500/50 hover:bg-green-500/10 text-zinc-400 hover:text-green-400 transition-all">
              <Icon className="w-3.5 h-3.5" aria-hidden />
              {name}
            </Link>
          ))}
          <button
            onClick={handleSignOut}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded border border-zinc-700 hover:border-red-500/50 hover:bg-red-500/10 text-zinc-400 hover:text-red-400 transition-all cursor-pointer"
            title="Sign Out"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>SIGN OUT</span>
          </button>
        </div>
      </header>

      {never > 0 && (
        <p className="px-4 py-2 border-b border-amber-900/40 bg-zinc-950 text-xs text-amber-400 flex-shrink-0">
          {never.toLocaleString("en")} allowed {never === 1 ? "action" : "actions"} of the last 7 days {never === 1 ? "was" : "were"} never reviewed: the auditor had no time for {never === 1 ? "it" : "them"} within 24 hours.
        </p>
      )}

      <div className="flex-1 grid grid-cols-1 md:grid-cols-3 gap-0 relative min-h-0">

        <div className="hidden md:block h-full overflow-y-auto border-r border-green-900/30 scrollbar-dark">
          <LogFeed logs={logs} waiting={waiting} onWaiting={setWaiting} />
        </div>

        <div className="col-span-2 relative flex items-center justify-center overflow-hidden bg-[radial-gradient(circle_at_center,_var(--tw-gradient-stops))] from-zinc-900 to-black">
          <div className="absolute inset-0 z-0 flex items-center justify-center">
            <OnlyIfItWorks instead={<p className="text-xs text-zinc-500">The globe can&apos;t be shown in this browser. Everything else works.</p>}>
              <HoloGlobe logs={logs} />
            </OnlyIfItWorks>
          </div>

          <div className="absolute inset-0 z-10 pointer-events-none bg-[url('/noise.svg')] opacity-10"></div>
        </div>
      </div>
    </main>
  );
}
