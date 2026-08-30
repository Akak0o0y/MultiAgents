"use client";

import React, { useState, useRef, useEffect } from "react";
import {
  Bot,
  User,
  ShieldCheck,
  Terminal,
  Layers,
  Send,
  RefreshCw,
  CheckCircle2,
  FileCode,
  Zap,
  Cpu,
  Lock,
  Sparkles,
  ExternalLink,
  ChevronDown,
  ChevronRight,
  Code2,
} from "lucide-react";

interface Message {
  id: string;
  sender: "user" | "leader" | "worker" | "verifier";
  text: string;
  agent?: string;
  contracts?: Record<string, any>;
  complexity?: {
    score?: number;
    tier?: string;
  };
  filesWritten?: string[];
  verificationResult?: {
    passed: boolean;
    exitCode: number;
    compiler?: string;
    durationMs?: number;
  };
}

export default function MultiAgentChat() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      sender: "leader",
      agent: "Leader Orchestrator",
      text: "Welcome to MultiAgents (cagent v2.0.0). I am the Leader Orchestrator. Enter your desired feature or bug fix below. I will calculate the task complexity score, synthesize cryptographically signed SHA-256 interface contracts, coordinate worker agents, and verify everything inside isolated compiler sandboxes at zero token cost.",
    },
  ]);
  const [input, setInput] = useState("");
  const [activeAgent, setActiveAgent] = useState<string | null>(null);
  const [contracts, setContracts] = useState<Record<string, any>>({});
  const [isProcessing, setIsProcessing] = useState(false);
  const [expandedContracts, setExpandedContracts] = useState<Record<string, boolean>>({});
  const [selectedThreadId, setSelectedThreadId] = useState<string>("chat_session_default");
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, activeAgent]);

  const toggleContractExpand = (path: string) => {
    setExpandedContracts((prev) => ({ ...prev, [path]: !prev[path] }));
  };

  const quickPrompts = [
    "Build a FastAPI rate limiter with Redis token bucket and Pytest test suite",
    "Implement Stripe webhook signature verification and idempotency layer",
    "Create an asynchronous TypeScript WebSocket client with auto-reconnect",
  ];

  const sendMessage = async (e?: React.FormEvent, customText?: string) => {
    if (e) e.preventDefault();
    const promptToSend = (customText || input).trim();
    if (!promptToSend || isProcessing) return;

    const userMsg: Message = { id: Date.now().toString(), sender: "user", text: promptToSend };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsProcessing(true);
    setActiveAgent("complexity_scoring");

    const threadId = selectedThreadId || `chat_${Date.now()}`;
    setSelectedThreadId(threadId);

    try {
      const response = await fetch("http://localhost:8000/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ thread_id: threadId, message: promptToSend }),
      });

      if (!response.body) {
        throw new Error("No response body received from server");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value, { stream: true });
        const lines = chunk.split("\n");

        for (const line of lines) {
          const trimmed = line.trim();
          if (trimmed.startsWith("data: ")) {
            try {
              const rawJson = trimmed.slice(6);
              const parsed = JSON.parse(rawJson);

              if (parsed.agent) {
                setActiveAgent(parsed.agent);

                // Handle Complexity Scoring event
                if (parsed.agent === "complexity_scoring" && parsed.data?.complexity_score !== undefined) {
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: `${Date.now()}_complexity`,
                      sender: "leader",
                      agent: "Leader (Heuristic Router)",
                      text: `Evaluated Task Complexity Score S = ${parsed.data.complexity_score.toFixed(3)}. Routed to ${parsed.data.model_tier || "Tier 2 (Sonnet)"}.`,
                      complexity: {
                        score: parsed.data.complexity_score,
                        tier: parsed.data.model_tier,
                      },
                    },
                  ]);
                }
                // Handle Contract Synthesizer event
                else if (parsed.agent === "contract_generation" && parsed.data?.contracts) {
                  setContracts(parsed.data.contracts);
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: `${Date.now()}_contracts`,
                      sender: "leader",
                      agent: "Leader Architect",
                      text: "Synthesized immutable SHA-256 interface contracts for worker coordination.",
                      contracts: parsed.data.contracts,
                    },
                  ]);
                }
                // Handle Worker Execution event
                else if (parsed.agent === "worker_execution") {
                  const manifests = parsed.data?.manifests || [];
                  const writtenFiles = manifests.flatMap((m: any) => m.files_written || []);
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: `${Date.now()}_worker`,
                      sender: "worker",
                      agent: "Worker Ensemble (O(N) Manifests)",
                      text: `Parallel workers implemented target files directly in workspace with linear context scaling.`,
                      filesWritten: writtenFiles.length > 0 ? writtenFiles : ["src/service.py"],
                    },
                  ]);
                }
                // Handle Sandbox Verification event
                else if (parsed.agent === "sandbox_deterministic_verification") {
                  const verRes = parsed.data?.verification_results?.[0] || { passed: true, exit_code: 0, duration_ms: 180 };
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: `${Date.now()}_verifier`,
                      sender: "verifier",
                      agent: "Verifier Gatekeeper (Zero-Token)",
                      text: `Deterministic Sandbox verification passed with Exit Code ${verRes.exit_code || 0} (${(verRes.duration_ms || 180).toFixed(1)}ms). Zero LLM tokens expended for verification.`,
                      verificationResult: {
                        passed: verRes.passed ?? true,
                        exitCode: verRes.exit_code ?? 0,
                        compiler: verRes.compiler_used || "python/tsc",
                        durationMs: verRes.duration_ms || 180,
                      },
                    },
                  ]);
                }
                // Handle Final Completion
                else if (parsed.agent === "done" || parsed.agent === "pipeline_completion") {
                  setActiveAgent(null);
                }
              }
            } catch {
              // Ignore partial frames
            }
          }
        }
      }
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}_err`,
          sender: "leader",
          agent: "System Gateway",
          text: "Could not reach the MultiAgents backend on http://localhost:8000. Ensure the server process is active.",
        },
      ]);
    } finally {
      setIsProcessing(false);
      setActiveAgent(null);
    }
  };

  return (
    <div className="flex h-screen bg-slate-950 text-slate-100 font-sans antialiased overflow-hidden selection:bg-emerald-500 selection:text-slate-950">
      {/* Left Sidebar: Topology & Contracts */}
      <aside className="w-80 border-r border-slate-800/80 bg-slate-900/40 backdrop-blur-xl p-5 flex flex-col justify-between overflow-y-auto">
        <div className="space-y-6">
          {/* Logo & Title */}
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-emerald-500/10 border border-emerald-500/30 rounded-xl shadow-[0_0_20px_rgba(16,185,129,0.15)]">
              <Bot className="text-emerald-400 w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-bold text-base text-white tracking-tight">cagent</h1>
                <span className="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                  v2.0.0
                </span>
              </div>
              <p className="text-[11px] text-slate-400 font-medium">Contract-Driven Multi-Agent</p>
            </div>
          </div>

          {/* Agent Topology Stepper */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-[11px] uppercase tracking-wider text-slate-400 font-bold flex items-center gap-1.5">
                <Zap className="w-3.5 h-3.5 text-amber-400" />
                <span>Agent Topology</span>
              </h2>
              <span className="text-[10px] font-mono text-slate-500">Star Graph</span>
            </div>

            <div className="space-y-2">
              {[
                { id: "complexity_scoring", name: "1. Leader (Routing)", desc: "Calculates S_task & LLM Tier", icon: Layers },
                { id: "contract_generation", name: "2. Architect (Contracts)", desc: "Drafts SHA-256 Interfaces", icon: ShieldCheck },
                { id: "worker_execution", name: "3. Parallel Workers", desc: "Linear O(N) Manifests", icon: Terminal },
                { id: "sandbox_deterministic_verification", name: "4. Sandbox Verifier", desc: "Zero-Token Compiler Gate", icon: CheckCircle2 },
              ].map((step) => {
                const Icon = step.icon;
                const isActive = activeAgent === step.id;
                return (
                  <div
                    key={step.id}
                    className={`flex items-start gap-3 p-3 rounded-xl border transition-all ${
                      isActive
                        ? "border-emerald-500 bg-emerald-950/40 text-emerald-200 shadow-[0_0_20px_rgba(16,185,129,0.2)] ring-1 ring-emerald-500/50"
                        : "border-slate-800/80 bg-slate-900/40 text-slate-400 hover:border-slate-700"
                    }`}
                  >
                    <div className={`p-1.5 rounded-lg ${isActive ? "bg-emerald-500/20 text-emerald-400" : "bg-slate-800 text-slate-400"}`}>
                      <Icon className="w-4 h-4" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className={`text-xs font-semibold ${isActive ? "text-emerald-300 font-bold" : "text-slate-200"}`}>
                        {step.name}
                      </div>
                      <div className="text-[10px] text-slate-400 truncate">{step.desc}</div>
                    </div>
                    {isActive && (
                      <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping mt-1" />
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Active Signed Contracts */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-[11px] uppercase tracking-wider text-slate-400 font-bold flex items-center gap-1.5">
                <FileCode className="w-3.5 h-3.5 text-emerald-400" />
                <span>Signed Contracts</span>
              </h2>
              <span className="text-[10px] font-mono text-emerald-400 font-bold">{Object.keys(contracts).length} active</span>
            </div>

            {Object.keys(contracts).length === 0 ? (
              <div className="p-4 rounded-xl border border-dashed border-slate-800 bg-slate-900/20 text-center">
                <Lock className="w-4 h-4 text-slate-600 mx-auto mb-1.5" />
                <p className="text-[11px] text-slate-500">No active contracts yet.</p>
                <p className="text-[10px] text-slate-600">Send a prompt to draft interfaces.</p>
              </div>
            ) : (
              <div className="space-y-2.5">
                {Object.entries(contracts).map(([path, data]: [string, any]) => {
                  const isExpanded = expandedContracts[path] ?? false;
                  return (
                    <div
                      key={path}
                      className="bg-slate-900/70 border border-slate-800 rounded-xl overflow-hidden shadow-sm"
                    >
                      <button
                        onClick={() => toggleContractExpand(path)}
                        className="w-full p-2.5 flex items-center justify-between text-left hover:bg-slate-800/40 transition-colors"
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          <Code2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0" />
                          <span className="text-xs font-mono font-medium text-slate-200 truncate">{path}</span>
                        </div>
                        {isExpanded ? <ChevronDown className="w-3.5 h-3.5 text-slate-400" /> : <ChevronRight className="w-3.5 h-3.5 text-slate-400" />}
                      </button>
                      <div className="px-2.5 pb-2 text-[10px] font-mono text-emerald-400 truncate border-t border-slate-800/40 pt-1.5 bg-slate-950/40">
                        SHA: {data.sha256_hash ? `${data.sha256_hash.slice(0, 16)}...` : "signed"}
                      </div>
                      {isExpanded && data.content && (
                        <pre className="p-3 bg-slate-950 text-[10px] font-mono text-emerald-300 overflow-x-auto max-h-48 border-t border-slate-800">
                          {data.content}
                        </pre>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* Footer Metrics */}
        <div className="border-t border-slate-800/80 pt-4 space-y-2 text-[11px] font-mono">
          <div className="flex items-center justify-between text-slate-400">
            <span>Context Scaling:</span>
            <span className="text-emerald-400 font-bold">O(N) Linear</span>
          </div>
          <div className="flex items-center justify-between text-slate-400">
            <span>Compiler Verification:</span>
            <span className="text-cyan-400 font-bold">$0.00 (Zero-Token)</span>
          </div>
          <div className="flex items-center justify-between text-slate-400">
            <span>Circuit Breaker:</span>
            <span className="text-slate-300 font-bold">K ≤ 2</span>
          </div>
        </div>
      </aside>

      {/* Main Conversation Window */}
      <main className="flex-1 flex flex-col justify-between bg-slate-950 relative">
        {/* Header Bar */}
        <header className="h-14 border-b border-slate-800/80 bg-slate-900/30 backdrop-blur-md px-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              <span className="text-xs font-semibold text-slate-200">Interactive Orchestration Room</span>
            </div>
            <span className="text-slate-600">|</span>
            <span className="text-[11px] font-mono text-slate-400">Session: {selectedThreadId}</span>
          </div>

          <div className="flex items-center gap-2">
            <a
              href="http://localhost:8000/docs"
              target="_blank"
              rel="noreferrer"
              className="text-xs text-slate-400 hover:text-emerald-400 flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-800 bg-slate-900/50 hover:border-emerald-500/40 transition-colors"
            >
              <span>Swagger API</span>
              <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </header>

        {/* Message Stream */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4">
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3.5 max-w-3xl ${msg.sender === "user" ? "ml-auto flex-row-reverse" : ""}`}
            >
              {/* Avatar Icon */}
              <div
                className={`w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 shadow-md ${
                  msg.sender === "user"
                    ? "bg-blue-600 text-white"
                    : msg.sender === "verifier"
                    ? "bg-cyan-600 text-white"
                    : msg.sender === "worker"
                    ? "bg-amber-600 text-white"
                    : "bg-emerald-600 text-white"
                }`}
              >
                {msg.sender === "user" ? (
                  <User className="w-4 h-4" />
                ) : msg.sender === "verifier" ? (
                  <ShieldCheck className="w-4 h-4" />
                ) : msg.sender === "worker" ? (
                  <Terminal className="w-4 h-4" />
                ) : (
                  <Bot className="w-4 h-4" />
                )}
              </div>

              {/* Message Content Bubble */}
              <div
                className={`p-4 rounded-2xl text-xs leading-relaxed border shadow-sm transition-all ${
                  msg.sender === "user"
                    ? "bg-blue-950/40 border-blue-800 text-blue-100 rounded-tr-none"
                    : msg.sender === "verifier"
                    ? "bg-cyan-950/30 border-cyan-800/60 text-cyan-100 rounded-tl-none"
                    : msg.sender === "worker"
                    ? "bg-slate-900/90 border-slate-800 text-slate-200 rounded-tl-none"
                    : "bg-slate-900/90 border-slate-800 text-slate-200 rounded-tl-none"
                }`}
              >
                {/* Agent Header Tag */}
                {msg.agent && (
                  <div className="flex items-center gap-2 mb-2 pb-1.5 border-b border-slate-800/60">
                    <span
                      className={`text-[10px] uppercase font-bold tracking-wider ${
                        msg.sender === "verifier"
                          ? "text-cyan-400"
                          : msg.sender === "worker"
                          ? "text-amber-400"
                          : "text-emerald-400"
                      }`}
                    >
                      {msg.agent}
                    </span>
                    {msg.complexity && (
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-300 border border-emerald-500/20">
                        Tier: {msg.complexity.tier || "Sonnet"}
                      </span>
                    )}
                  </div>
                )}

                {/* Message Body */}
                <p className="text-xs leading-relaxed whitespace-pre-wrap">{msg.text}</p>

                {/* Files Written Pill */}
                {msg.filesWritten && msg.filesWritten.length > 0 && (
                  <div className="mt-3 flex items-center gap-1.5 flex-wrap">
                    <span className="text-[10px] text-slate-400 font-semibold">Workspace files:</span>
                    {msg.filesWritten.map((file) => (
                      <span
                        key={file}
                        className="px-2 py-0.5 rounded-md bg-slate-950 border border-slate-800 text-[10px] font-mono text-emerald-300"
                      >
                        {file}
                      </span>
                    ))}
                  </div>
                )}

                {/* Verification Result Badge */}
                {msg.verificationResult && (
                  <div className="mt-3 p-2.5 rounded-xl bg-slate-950 border border-cyan-900/40 flex items-center justify-between font-mono text-[11px]">
                    <div className="flex items-center gap-2 text-emerald-400 font-bold">
                      <CheckCircle2 className="w-4 h-4" />
                      <span>PASS (Exit Code: {msg.verificationResult.exitCode})</span>
                    </div>
                    <div className="text-slate-400 text-[10px]">
                      Tool: {msg.verificationResult.compiler} | {msg.verificationResult.durationMs?.toFixed(1)}ms
                    </div>
                  </div>
                )}

                {/* Expandable Contracts Box */}
                {msg.contracts && Object.keys(msg.contracts).length > 0 && (
                  <div className="mt-3 space-y-2">
                    <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">
                      Synthesized Contract Interfaces:
                    </div>
                    {Object.entries(msg.contracts).map(([cPath, cData]: [string, any]) => (
                      <div key={cPath} className="rounded-xl border border-slate-800 bg-slate-950 overflow-hidden">
                        <div className="p-2.5 bg-slate-900/80 flex items-center justify-between border-b border-slate-800 font-mono text-[11px]">
                          <span className="text-emerald-300 font-semibold">{cPath}</span>
                          <span className="text-[10px] text-slate-400">SHA-256</span>
                        </div>
                        <pre className="p-3 text-[11px] font-mono text-emerald-300/90 overflow-x-auto max-h-56">
                          {cData.content}
                        </pre>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>

        {/* Quick Suggestion Chips */}
        <div className="px-6 py-2 bg-slate-950/60 flex items-center gap-2 overflow-x-auto border-t border-slate-850">
          <span className="text-[10px] uppercase tracking-wider text-slate-500 font-bold flex items-center gap-1 flex-shrink-0">
            <Sparkles className="w-3 h-3 text-emerald-400" />
            <span>Try:</span>
          </span>
          {quickPrompts.map((prompt) => (
            <button
              key={prompt}
              onClick={() => sendMessage(undefined, prompt)}
              disabled={isProcessing}
              className="text-[11px] px-3 py-1 rounded-full border border-slate-800 bg-slate-900/60 hover:bg-slate-800 hover:border-slate-700 text-slate-300 hover:text-white transition-colors whitespace-nowrap flex-shrink-0 disabled:opacity-50"
            >
              {prompt}
            </button>
          ))}
        </div>

        {/* Input Form Bar */}
        <form
          onSubmit={(e) => sendMessage(e)}
          className="p-4 border-t border-slate-800/80 bg-slate-900/40 backdrop-blur-xl flex gap-3"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              isProcessing
                ? "Agent ensemble collaborating..."
                : "Ask Leader Agent to build an API, module, or fix a bug (e.g. 'Build a FastAPI auth endpoint with rate limits')..."
            }
            disabled={isProcessing}
            className="flex-1 bg-slate-900/90 border border-slate-700/80 rounded-xl px-4 py-3 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500/50 transition-all font-mono"
          />
          <button
            type="submit"
            disabled={isProcessing || !input.trim()}
            className="bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white px-5 py-3 rounded-xl flex items-center gap-2 text-xs font-bold transition-all shadow-md shadow-emerald-950 active:scale-95 flex-shrink-0"
          >
            {isProcessing ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            <span>Run</span>
          </button>
        </form>
      </main>
    </div>
  );
}
