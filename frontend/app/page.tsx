"use client";

import React, { useState, useRef, useEffect } from "react";
import { Bot, User, ShieldCheck, Terminal, Layers, Send, RefreshCw, CheckCircle2, FileCode, Zap } from "lucide-react";

interface Message {
  id: string;
  sender: "user" | "leader" | "worker";
  text: string;
  agent?: string;
  contracts?: Record<string, any>;
  complexity?: {
    score?: number;
    tier?: string;
  };
}

export default function MultiAgentChat() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      sender: "leader",
      text: "Hello! I am the Leader Orchestrator. Tell me what feature or API you'd like to build, and I will calculate task complexity, draft the SHA-256 contracts, and assign specialized worker agents with zero-token sandbox verification.",
    },
  ]);
  const [input, setInput] = useState("");
  const [activeAgent, setActiveAgent] = useState<string | null>(null);
  const [contracts, setContracts] = useState<Record<string, any>>({});
  const [isProcessing, setIsProcessing] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, activeAgent]);

  const sendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isProcessing) return;

    const userText = input;
    const userMsg: Message = { id: Date.now().toString(), sender: "user", text: userText };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsProcessing(true);
    setActiveAgent("complexity_scoring");

    const threadId = `chat_${Date.now()}`;

    try {
      const response = await fetch("http://localhost:8000/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ thread_id: threadId, message: userText }),
      });

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();

      if (!reader) return;

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split("\n");

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            try {
              const parsed = JSON.parse(line.replace("data: ", ""));
              if (parsed.agent) {
                setActiveAgent(parsed.agent);

                if (parsed.agent === "complexity_scoring" && parsed.data?.complexity_score !== undefined) {
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: Date.now().toString(),
                      sender: "leader",
                      agent: "Leader (Heuristic Router)",
                      text: `Calculated Task Complexity Score: ${parsed.data.complexity_score.toFixed(3)} | Routed Model Tier: ${parsed.data.model_tier || "Tier 2 (Sonnet)"}`,
                      complexity: {
                        score: parsed.data.complexity_score,
                        tier: parsed.data.model_tier,
                      },
                    },
                  ]);
                } else if (parsed.agent === "contract_generation" && parsed.data?.contracts) {
                  setContracts(parsed.data.contracts);
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: Date.now().toString(),
                      sender: "leader",
                      agent: "Leader Architect",
                      text: "Synthesized immutable SHA-256 interface contracts for worker coordination.",
                      contracts: parsed.data.contracts,
                    },
                  ]);
                } else if (parsed.agent === "worker_execution") {
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: Date.now().toString(),
                      sender: "worker",
                      agent: "Worker Ensemble",
                      text: "Workers generated implementation files adhering to contract specifications.",
                    },
                  ]);
                } else if (parsed.agent === "sandbox_deterministic_verification" && parsed.data?.status === "completed") {
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: Date.now().toString(),
                      sender: "leader",
                      agent: "Verifier Gatekeeper",
                      text: "Zero-token deterministic sandbox verification passed (Exit Code: 0). Ready for deployment.",
                    },
                  ]);
                }
              }
            } catch {
              // Ignore non-json frames
            }
          }
        }
      }
    } catch {
      setMessages((prev) => [
        ...prev,
        { id: Date.now().toString(), sender: "leader", text: "Error connecting to the multi-agent backend server on http://localhost:8000." },
      ]);
    } finally {
      setIsProcessing(false);
      setActiveAgent(null);
    }
  };

  return (
    <div className="flex h-screen bg-slate-950 text-slate-100 font-mono">
      {/* Sidebar: Agents & System Health */}
      <div className="w-80 border-r border-slate-800 p-4 flex flex-col justify-between overflow-y-auto">
        <div>
          <div className="flex items-center gap-2 mb-6">
            <div className="p-2 bg-emerald-500/10 border border-emerald-500/30 rounded-lg">
              <Bot className="text-emerald-400 w-6 h-6" />
            </div>
            <div>
              <h1 className="font-bold text-base text-emerald-400 tracking-tight">cagent Hub</h1>
              <p className="text-[10px] text-slate-400">Contract-Driven Multi-Agent</p>
            </div>
          </div>

          <h2 className="text-xs uppercase text-slate-500 font-bold mb-3 tracking-wider flex items-center gap-1.5">
            <Zap className="w-3.5 h-3.5 text-amber-400" />
            <span>Agent Pipeline</span>
          </h2>
          <div className="space-y-2">
            {[
              { id: "complexity_scoring", name: "1. Leader (Routing)", icon: Layers },
              { id: "contract_generation", name: "2. Architect (Contracts)", icon: ShieldCheck },
              { id: "worker_execution", name: "3. Parallel Workers", icon: Terminal },
              { id: "sandbox_deterministic_verification", name: "4. Sandbox Verifier", icon: CheckCircle2 },
            ].map((step) => {
              const Icon = step.icon;
              const isActive = activeAgent === step.id;
              return (
                <div
                  key={step.id}
                  className={`flex items-center gap-3 p-2.5 rounded-md text-xs border transition-all ${
                    isActive
                      ? "border-emerald-500 bg-emerald-950/40 text-emerald-300 shadow-[0_0_15px_rgba(16,185,129,0.15)] animate-pulse"
                      : "border-slate-800 bg-slate-900/50 text-slate-400"
                  }`}
                >
                  <Icon className={`w-4 h-4 ${isActive ? "text-emerald-400" : "text-slate-500"}`} />
                  <span className="font-medium">{step.name}</span>
                </div>
              );
            })}
          </div>

          {Object.keys(contracts).length > 0 && (
            <div className="mt-6">
              <h2 className="text-xs uppercase text-slate-500 font-bold mb-2 tracking-wider flex items-center gap-1.5">
                <FileCode className="w-3.5 h-3.5 text-emerald-400" />
                <span>Active Contracts</span>
              </h2>
              <div className="space-y-2">
                {Object.entries(contracts).map(([path, data]: [string, any]) => (
                  <div key={path} className="bg-slate-900 border border-slate-800 p-2.5 rounded text-xs space-y-1">
                    <div className="text-slate-300 font-bold truncate">{path}</div>
                    <div className="text-[10px] text-emerald-400 font-mono truncate">
                      SHA: {data.sha256_hash ? data.sha256_hash.slice(0, 16) + "..." : "signed"}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="text-[11px] text-slate-500 border-t border-slate-800 pt-3 flex flex-col gap-1">
          <div>
            Scaling: <span className="text-emerald-400 font-bold">O(N) Linear</span>
          </div>
          <div>
            Cost: <span className="text-cyan-400 font-bold">$0.00 Verifier</span>
          </div>
        </div>
      </div>

      {/* Main Chat Conversation */}
      <div className="flex-1 flex flex-col justify-between bg-slate-950">
        {/* Messages Stream */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4">
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3 max-w-3xl ${msg.sender === "user" ? "ml-auto flex-row-reverse" : ""}`}
            >
              <div
                className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
                  msg.sender === "user" ? "bg-blue-600 text-white" : "bg-emerald-600 text-white"
                }`}
              >
                {msg.sender === "user" ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
              </div>

              <div
                className={`p-4 rounded-xl text-xs leading-relaxed border ${
                  msg.sender === "user"
                    ? "bg-blue-950/40 border-blue-800 text-blue-100 shadow-sm"
                    : "bg-slate-900/90 border-slate-800 text-slate-200 shadow-sm"
                }`}
              >
                {msg.agent && (
                  <div className="text-[10px] uppercase text-emerald-400 font-bold tracking-wider mb-1.5 flex items-center gap-1.5">
                    <ShieldCheck className="w-3 h-3" />
                    <span>{msg.agent}</span>
                  </div>
                )}
                <div>{msg.text}</div>

                {msg.contracts && (
                  <div className="mt-3">
                    <div className="text-[10px] text-slate-400 font-semibold mb-1">Contract Specification (.d.ts):</div>
                    <pre className="p-3 bg-slate-950 border border-slate-800 rounded-lg text-[11px] text-emerald-300 overflow-x-auto max-h-64">
                      {Object.values(msg.contracts)[0]?.content}
                    </pre>
                  </div>
                )}
              </div>
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>

        {/* Input Bar */}
        <form onSubmit={sendMessage} className="p-4 border-t border-slate-800 bg-slate-900/40 backdrop-blur-md flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              isProcessing
                ? "Agents are collaborating..."
                : "Describe a feature or API (e.g., 'Build a FastAPI auth endpoint with rate limits')..."
            }
            disabled={isProcessing}
            className="flex-1 bg-slate-900 border border-slate-700 rounded-lg px-4 py-3 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-emerald-500 transition-colors"
          />
          <button
            type="submit"
            disabled={isProcessing || !input.trim()}
            className="bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white px-5 py-3 rounded-lg flex items-center gap-2 text-xs font-bold transition-all shadow-md active:scale-95"
          >
            {isProcessing ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            <span>Send</span>
          </button>
        </form>
      </div>
    </div>
  );
}
