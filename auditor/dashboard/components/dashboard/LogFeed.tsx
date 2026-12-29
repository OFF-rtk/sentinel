"use client";

import type { LogEntry } from "@/lib/records";
import { list, number, text } from "@/lib/text";
import { Terminal, ShieldAlert, ShieldCheck, Activity, ChevronRight } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import Link from "next/link";

// Create a motion-enabled Link component
const MotionLink = motion.create(Link);

export default function LogFeed({ logs, waiting, onWaiting }:
    { logs: LogEntry[]; waiting: boolean; onWaiting: (only: boolean) => void }) {

    return (
        <div className="h-full flex flex-col font-mono text-xs">
            {/* Header */}
            <div className="p-3 border-b border-green-900/30 flex justify-between items-center bg-zinc-900/80">
                <div className="flex items-center gap-2 text-zinc-400">
                    <Terminal size={14} />
                    <span className="font-bold tracking-wider">NET_TRAFFIC</span>
                </div>
                <div className="flex items-center gap-2">
                    <span className="h-1.5 w-1.5 rounded-full bg-green-500 animate-pulse"></span>
                    <span className="text-[10px] tracking-widest text-zinc-500">LINKED</span>
                </div>
            </div>

            {/* Everything, or only the cases that wait for a person */}
            <div className="flex border-b border-green-900/30 text-[10px]">
                {[["NEWEST", false], ["WAITING FOR A PERSON", true]].map(([label, only]) => (
                    <button key={String(label)} onClick={() => onWaiting(only === true)} aria-pressed={waiting === only}
                        className={`flex-1 p-2 cursor-pointer transition-colors ${waiting === only ? "bg-zinc-800 text-white" : "text-zinc-500 hover:text-zinc-300"}`}>
                        {label}
                    </button>
                ))}
            </div>

            {waiting && logs.length > 0 && (
                <p className="px-3 pt-2 text-[10px] text-zinc-500">{logs.length} of {logs[0].total}, blocks first</p>
            )}

            {/* The List */}
            <div className="flex-1 overflow-y-auto p-2 space-y-2 scrollbar-thin scrollbar-thumb-zinc-800 scrollbar-track-transparent">
                <AnimatePresence mode="popLayout">
                    {logs.map((log) => {
                        const payload = log.payload;
                        const analysis = payload.sentinel_analysis;
                        const risk = number(analysis?.risk_score);
                        const isRisk = risk > 0.5;
                        const signs = list(analysis?.anomaly_vectors);

                        return (
                            <MotionLink
                                key={log.event_id}
                                href={`/investigate/${encodeURIComponent(log.event_id)}`}
                                className={`block p-3 border-l-2 rounded bg-zinc-900/40 hover:bg-zinc-800/80 cursor-pointer transition-colors group ${isRisk ? 'border-red-500/80' : 'border-green-500/50'}`}
                                layout
                                initial={{ opacity: 0, x: -20 }}
                                animate={{ opacity: 1, x: 0 }}
                                exit={{ opacity: 0 }}
                            >
                                {/* Row 1: Time & Risk Icon */}
                                <div className="flex justify-between items-center mb-1">
                                    <span className="text-zinc-500 text-[10px] group-hover:text-zinc-300 transition-colors">
                                        {new Date(log.created_at).toLocaleTimeString()}
                                    </span>
                                    {isRisk ? (
                                        <ShieldAlert size={14} className="text-red-500 animate-pulse" />
                                    ) : (
                                        <ShieldCheck size={14} className="text-green-500" />
                                    )}
                                </div>

                                {/* Row 2: Action Type (The "What") */}
                                <div className={`font-bold truncate text-[11px] mb-1 ${isRisk ? 'text-red-200' : 'text-zinc-200'}`}>
                                    {text(payload.action_context?.action_type, "UNKNOWN ACTION").toUpperCase().replace(/_/g, " ")}
                                </div>

                                {/* Row 3: Anomaly Tags (Only the first 2 to save space) */}
                                {isRisk && signs.length > 0 && (
                                    <div className="flex flex-wrap gap-1 mb-2">
                                        {signs.slice(0, 2).map((ano, i) => (
                                            <span key={i} className="px-1 py-0.5 bg-red-900/40 text-red-300 text-[9px] rounded border border-red-800/30 truncate max-w-[100px]">
                                                {text(ano)}
                                            </span>
                                        ))}
                                        {signs.length > 2 && (
                                            <span className="text-[9px] text-zinc-500">+{signs.length - 2}</span>
                                        )}
                                    </div>
                                )}

                                {log.review?.outcome === "WAITS_FOR_PERSON" && !log.judged && (
                                    <div className="mb-2 text-[9px] font-bold text-amber-400">WAITS FOR A PERSON</div>
                                )}
                                {log.review?.outcome === "NOT_REVIEWED" && !log.judged && (
                                    <div className="mb-2 text-[9px] font-bold text-zinc-400">NOT REVIEWED</div>
                                )}

                                {/* Row 4: User & Score */}
                                <div className="flex justify-between items-center text-[10px] text-zinc-500 border-t border-zinc-800/50 pt-1.5 mt-1">
                                    <span className="min-w-0 mr-2">
                                        <span className="block truncate max-w-[110px] text-zinc-400" title={log.app}>{log.app}</span>
                                        <span className="block truncate max-w-[110px]">{text(payload.actor?.user_id, "unknown")}</span>
                                    </span>

                                    <div className="flex items-center gap-1">
                                        <span>RISK:</span>
                                        <span className={`font-bold ${isRisk ? "text-red-400" : "text-green-400"}`}>
                                            {risk.toFixed(2)}
                                        </span>
                                        <ChevronRight size={10} className="text-zinc-600 group-hover:text-zinc-300 group-hover:translate-x-0.5 transition-transform" />
                                    </div>
                                </div>
                            </MotionLink>
                        );
                    })}
                </AnimatePresence>

                {logs.length === 0 && (
                    <div className="h-full flex flex-col items-center justify-center text-zinc-700 space-y-2 opacity-50">
                        <Activity className="animate-pulse" />
                        <p>{waiting ? "NO CASE WAITS" : "SCANNING..."}</p>
                    </div>
                )}
            </div>
        </div>
    );
}

