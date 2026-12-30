"use client";

import { useState, useMemo, useCallback, use } from "react";
import { ReactFlow, Background, Controls, Edge, Node, BackgroundVariant } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { usePolling } from "@/lib/usePolling";
import AgentCard from "@/components/dashboard/investigate/AgentCard";
import InspectorPanel from "@/components/dashboard/investigate/InspectorPanel";
import MetadataPanel from "@/components/dashboard/investigate/MetadataPanel";
import PersonStrip from "@/components/dashboard/investigate/PersonStrip";
import type { Block, LogEntry, Look, Review, Verdict } from "@/lib/records";
import { text } from "@/lib/text";
import Link from "next/link";
import { ArrowLeft, Play, Activity } from "lucide-react";

type Trace = {
    id: string;
    agent_role: string;
    status: string;
    output: { msg?: unknown; risk?: unknown; verdict?: unknown; action?: unknown };
    created_at: string;
};

const nodeTypes = { agent: AgentCard };

// 📐 CONFIG: Input is back at 0
const COLUMN_CONFIG: Record<string, number> = {
    'trigger': 0,   // Input Node
    'triage': 1,
    'intel': 2,
    'judge': 3,
    'ciso': 3,      // CISO stacks with Judge
    'enforcer': 4   // Only in reviews from before the AI's answer lost its effect (issue 24)
};

const COL_WIDTH = 350;
const ROW_HEIGHT = 180;

/** What the review ended in. It never sounds like something was done: the AI only recommends (D-060). */
function ReviewResult({ review, judged }: { review: Review; judged: boolean }) {
    const waits = review.outcome === "WAITS_FOR_PERSON" && !judged;
    return (
        <div role="status" className={`flex-none px-4 py-2 border-b border-zinc-800 text-xs break-words ${waits ? "bg-amber-950/60 text-amber-200" : "bg-zinc-900 text-zinc-300"}`}>
            <strong>
                {waits ? "Waits for a person."
                    : review.outcome === "RECOMMENDED" ? `The AI recommends ${review.recommendation}. This changed nothing.`
                        : review.outcome === "CLEARED" ? "No review by the AI was needed."
                            : review.outcome === "NOT_REVIEWED" ? "Nobody reviewed this record, and it was not cleared."
                                : "The AI had no recommendation."}
            </strong>{" "}
            {text(review.reason)}
            {/* What a model gets: auditor/api/agents/record.py */}
            {review.outcome === "RECOMMENDED" && <p className="text-zinc-400">The AI saw no free text, such as a note or the recipient. Read those yourself.</p>}
        </div>
    );
}

export default function InvestigationPage({ params }: { params: Promise<{ id: string }> }) {
    const { id } = use(params);

    // State
    const [log, setLog] = useState<LogEntry | null>(null);
    const [review, setReview] = useState<Review | null>(null);
    const [byPeople, setByPeople] = useState<{ verdict: Verdict | null; block: Block | null; looks: Look[] }>({ verdict: null, block: null, looks: [] });
    const [missing, setMissing] = useState(false);
    const [traceHistory, setTraceHistory] = useState<Trace[]>([]);
    const [visibleCount, setVisibleCount] = useState<number>(0);
    const [isReplaying, setIsReplaying] = useState(false);
    const [selectedNode, setSelectedNode] = useState<Node | null>(null);

    // Fetch Logic: new steps show up at once, unless a replay is running
    const url = `/api/logs/${encodeURIComponent(id)}`;
    const askNow = usePolling<{ log: LogEntry; traces: Trace[]; review: Review | null } & Partial<typeof byPeople>>(url, ({ log, traces, review, verdict = null, block = null, looks = [] }) => {
        setLog((shown) => shown ?? log);
        setTraceHistory((shown) => shown.length === traces.length ? shown : traces);
        setReview((shown) => shown ?? review); // the first result stays
        // The same answer comes every 2 seconds: only a change draws the page again
        const now = { verdict, block, looks };
        setByPeople((shown) => JSON.stringify(shown) === JSON.stringify(now) ? shown : now);
        if (!isReplaying) setVisibleCount(traces.length);
    }, () => { setLog(null); setMissing(true); }); // also when it was taken away while the page is open

    // Replay Logic
    const runReplay = useCallback(() => {
        if (isReplaying) return;
        setIsReplaying(true);
        setVisibleCount(0);
        setSelectedNode(null);

        let step = 0;
        // We add 1 extra step for the Input Node which is always there 
        // but we want to simulate the "flow" starting
        const totalSteps = traceHistory.length;

        const interval = setInterval(() => {
            step++;
            setVisibleCount(step);
            if (step >= totalSteps) {
                clearInterval(interval);
                setIsReplaying(false);
            }
        }, 600);

    }, [traceHistory, isReplaying]);

    // Graph Logic
    const { nodes, edges } = useMemo(() => {
        const currentTraces = traceHistory.slice(0, visibleCount);
        const newNodes: Node[] = [];
        const newEdges: Edge[] = [];
        const columnDepths: Record<number, number> = { 0: 0, 1: 0, 2: 0, 3: 0, 4: 0 };

        // --- 1. The Input Node (Restored!) ---
        if (log) {
            newNodes.push({
                id: 'input',
                position: { x: 0, y: 0 },
                type: 'agent',
                data: {
                    role: 'trigger',
                    title: 'INCOMING SIGNAL',
                    content: `${text(log.payload.action_context?.action_type, 'Event')} via ${text(log.payload.network_context?.ip_address, 'unknown')}`,
                    fullOutput: log.cut?.start ?? log.payload,
                    status: 'SUCCESS', // Always green
                    timestamp: log.created_at
                }
            });
            columnDepths[0] += 1;
        }

        // --- 2. The Agents ---
        currentTraces.forEach((trace, index) => {
            const nodeId = `trace-${trace.id}`;
            const roleKey = trace.agent_role.toLowerCase();

            const colIndex = COLUMN_CONFIG[roleKey] ?? 1;
            const rowIndex = columnDepths[colIndex];

            const xPos = colIndex * COL_WIDTH;
            const yPos = rowIndex * ROW_HEIGHT;
            columnDepths[colIndex] += 1;

            let content = text(trace.output.msg, "Processing...");
            let badge = null, badgeColor = "";

            if (trace.agent_role === "TRIAGE" && trace.status === "COMPLETED") {
                content = trace.output.risk === "HIGH" ? `Risk HIGH. Vectors detected.` : `Risk LOW.`;
            }
            if ((trace.agent_role === "JUDGE" || trace.agent_role === "CISO") && trace.output.verdict) {
                badge = text(trace.output.verdict);
                badgeColor = badge === "BLOCK" ? "border-red-500 text-red-500"
                    : badge === "ALLOW" ? "border-green-500 text-green-500" : "border-amber-500 text-amber-500";
            }
            if (trace.agent_role === "ENFORCER" && trace.output.action === "SESSION_TERMINATED") {
                badge = "KILLED";
                badgeColor = "border-red-600 bg-red-900 text-white";
            }

            newNodes.push({
                id: nodeId,
                position: { x: xPos, y: yPos },
                type: 'agent',
                data: {
                    role: roleKey,
                    title: `${trace.agent_role}`,
                    content: content,
                    fullOutput: trace.output,
                    status: trace.status,
                    badge, badgeColor,
                    timestamp: trace.created_at
                }
            });

            // Edges
            // First agent connects to Input, others connect to previous agent
            const prevNodeId = index === 0 ? 'input' : `trace-${currentTraces[index - 1].id}`;

            newEdges.push({
                id: `e-${prevNodeId}-${nodeId}`,
                source: prevNodeId,
                target: nodeId,
                animated: trace.status === "THINKING",
                type: 'smoothstep',
                style: { stroke: trace.status === "FAILED" ? '#ef4444' : '#555', strokeWidth: 2 }
            });
        });

        return { nodes: newNodes, edges: newEdges };
    }, [traceHistory, visibleCount, log]);


    if (!log && missing) return (
        <div className="h-screen bg-[#09090b] flex flex-col items-center justify-center gap-4 text-zinc-400 font-mono text-sm">
            <p>No record has the ID {id}.</p>
            <Link href="/" className="text-green-500 underline">Back to the feed</Link>
        </div>
    );
    if (!log) return <div className="h-screen bg-[#09090b] flex items-center justify-center text-zinc-500 font-mono">LOADING_CASE_FILE...</div>;

    return (
        <div className="h-screen w-full bg-[#09090b] flex flex-col font-mono overflow-hidden">

            {/* Header */}
            <header className="flex-none h-14 px-4 border-b border-zinc-800 bg-[#09090b] flex justify-between items-center z-30 relative">
                <div className="flex items-center gap-4">
                    <Link href="/" className="p-2 hover:bg-zinc-800 rounded-full text-zinc-400 transition-colors"><ArrowLeft size={18} /></Link>
                    <div>
                        <h1 className="text-xs font-bold text-zinc-100 tracking-wider">INVESTIGATION ID: <span className="text-green-500 font-mono">{log.event_id}</span></h1>
                    </div>
                </div>
                <div className="flex items-center gap-4">
                    <button onClick={runReplay} disabled={isReplaying} className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-[10px] font-bold transition-all ${isReplaying ? 'bg-zinc-800 text-zinc-500' : 'bg-green-600 hover:bg-green-500 text-white'}`}>
                        {isReplaying ? <Activity size={12} className="animate-spin" /> : <Play size={12} fill="currentColor" />}
                        {isReplaying ? 'REPLAYING...' : 'RUN SIMULATION'}
                    </button>
                </div>
            </header>

            {review && <ReviewResult review={review} judged={byPeople.verdict !== null} />}
            <PersonStrip key={id} url={url} ofCase={log.event_id} {...byPeople} onDone={askNow} />
            {log.cut && (
                <p className="flex-none px-4 py-2 border-b border-zinc-800 text-xs text-zinc-400">
                    This record is too large to show whole ({log.cut.characters.toLocaleString()} characters). Long values are cut, and
                    INCOMING SIGNAL has its beginning.
                </p>
            )}

            <div className="flex-1 flex overflow-hidden relative">
                {/* Left Sidebar */}
                <div className="flex-none z-20">
                    <MetadataPanel log={log} />
                </div>

                {/* Right Canvas */}
                <div className="flex-1 relative bg-black">
                    <ReactFlow
                        nodes={nodes}
                        edges={edges}
                        nodeTypes={nodeTypes}
                        onNodeClick={(_, node) => setSelectedNode(node)}
                        defaultViewport={{ x: 50, y: 150, zoom: 1 }}
                        minZoom={0.1}
                        maxZoom={1.5}
                        proOptions={{ hideAttribution: true }}
                    >
                        <Background color="#222" gap={24} size={1} variant={BackgroundVariant.Dots} />
                        <Controls className="!bg-zinc-800 !border-zinc-700 !fill-zinc-400 !rounded-lg !shadow-xl" />
                    </ReactFlow>

                    <InspectorPanel selectedNode={selectedNode} onClose={() => setSelectedNode(null)} />

                    {/* Waiting State */}
                    {nodes.length === 1 && !isReplaying && (
                        <div className="absolute top-20 left-1/2 -translate-x-1/2 px-4 py-2 bg-zinc-900/80 border border-zinc-800 rounded-full text-zinc-500 text-xs backdrop-blur-sm animate-pulse">
                            Waiting for Agents to start...
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
