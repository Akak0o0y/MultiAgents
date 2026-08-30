"use client";

import React, { useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Code,
  Cpu,
  FileCode,
  Flame,
  GitBranch,
  Layers,
  Play,
  RefreshCw,
  Shield,
  Terminal,
  Zap,
} from "lucide-react";
import { usePipelineStream } from "../hooks/usePipelineStream";

export default function DashboardPage() {
  const [prompt, setPrompt] = useState(
    "Implement Stripe webhook signature verification and idempotent charge handling in FastAPI"
  );
  const [maxRetries, setMaxRetries] = useState(2);

  const {
    threadId,
    status,
    events,
    contracts,
    activeContractHash,
    manifests,
    verifications,
    complexityScore,
    modelTier,
    gitPatch,
    startPipeline,
  } = usePipelineStream();

  const handleRun = (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim()) return;
    startPipeline(prompt, maxRetries);
  };

  return (
    <div className="min-h-screen bg-[#07090e] text-slate-100 p-4 md:p-8 font-sans">
      {/* Top Navbar */}
      <header className="max-w-7xl mx-auto flex flex-col md:flex-row items-start md:items-center justify-between pb-6 mb-8 border-b border-slate-800 gap-4">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-gradient-to-tr from-cyan-500 to-indigo-600 flex items-center justify-center shadow-lg shadow-cyan-500/20">
            <Zap className="h-6 w-6 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold tracking-tight text-white">MultiAgents</h1>
              <span className="text-xs px-2 py-0.5 rounded-full bg-cyan-950 text-cyan-400 border border-cyan-800 font-mono">
                v2.0.0
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Contract-Driven Coordination &bull; Zero-Token Verification &bull; $O(N)$ Context Scaling
            </p>
          </div>
        </div>

        {/* Global Status Pill */}
        <div className="flex items-center gap-3">
          <div
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs font-mono font-medium ${
              status === "running"
                ? "bg-amber-950/60 border-amber-800 text-amber-300 animate-pulse"
                : status === "completed"
                ? "bg-emerald-950/60 border-emerald-800 text-emerald-300"
                : status === "failed"
                ? "bg-rose-950/60 border-rose-800 text-rose-300"
                : "bg-slate-900 border-slate-800 text-slate-400"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                status === "running"
                  ? "bg-amber-400"
                  : status === "completed"
                  ? "bg-emerald-400"
                  : status === "failed"
                  ? "bg-rose-400"
                  : "bg-slate-500"
              }`}
            />
            {status.toUpperCase()}
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Left Column: Input Form & Metric Cards */}
        <div className="lg:col-span-5 flex flex-col gap-6">
          {/* Prompt Dispatch Box */}
          <div className="bg-[#0e131f] border border-slate-800/80 rounded-2xl p-5 shadow-xl">
            <h2 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
              <Terminal className="h-4 w-4 text-cyan-400" />
              Task Specification Dispatcher
            </h2>
            <form onSubmit={handleRun} className="flex flex-col gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-400 mb-1">
                  Goal / Issue Description
                </label>
                <textarea
                  rows={4}
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  className="w-full bg-[#080b12] border border-slate-800 rounded-xl p-3 text-sm text-slate-100 placeholder-slate-600 focus:outline-none focus:border-cyan-500 focus:ring-1 focus:ring-cyan-500 font-mono transition"
                  placeholder="Describe your architecture requirements..."
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-400 mb-1">
                    Circuit Breaker Bound (K)
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={5}
                    value={maxRetries}
                    onChange={(e) => setMaxRetries(Number(e.target.value))}
                    className="w-full bg-[#080b12] border border-slate-800 rounded-xl px-3 py-2 text-sm text-slate-100 font-mono focus:outline-none focus:border-cyan-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-400 mb-1">
                    Verification Sandbox
                  </label>
                  <div className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-xs font-mono text-cyan-300 flex items-center gap-2">
                    <Shield className="h-3.5 w-3.5" />
                    Isolated Docker / E2B
                  </div>
                </div>
              </div>

              <button
                type="submit"
                disabled={status === "running"}
                className="w-full mt-2 bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 disabled:opacity-50 text-white font-medium text-sm py-2.5 px-4 rounded-xl flex items-center justify-center gap-2 shadow-lg shadow-cyan-600/20 transition cursor-pointer"
              >
                {status === "running" ? (
                  <>
                    <RefreshCw className="h-4 w-4 animate-spin" />
                    Executing Graph Pipeline...
                  </>
                ) : (
                  <>
                    <Play className="h-4 w-4" />
                    Dispatch Contract Pipeline
                  </>
                )}
              </button>
            </form>
          </div>

          {/* Heuristic Complexity & Router Card */}
          <div className="bg-[#0e131f] border border-slate-800/80 rounded-2xl p-5 shadow-xl">
            <h2 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
              <Cpu className="h-4 w-4 text-indigo-400" />
              Routing & Complexity Heuristics
            </h2>

            <div className="grid grid-cols-2 gap-4">
              <div className="bg-[#080b12] border border-slate-800 rounded-xl p-3">
                <span className="text-xs text-slate-500 block mb-1">Heuristic Score $S_&#123;task&#125;$</span>
                <span className="text-2xl font-bold font-mono text-cyan-400">
                  {complexityScore !== null ? complexityScore.toFixed(3) : "--"}
                </span>
                <span className="text-[10px] text-slate-500 block mt-1">Normalized [0.00 - 1.00]</span>
              </div>

              <div className="bg-[#080b12] border border-slate-800 rounded-xl p-3">
                <span className="text-xs text-slate-500 block mb-1">Routed Model Tier</span>
                <span className="text-sm font-semibold text-indigo-300 block truncate">
                  {modelTier || "Awaiting Task"}
                </span>
                <span className="text-[10px] text-slate-500 block mt-1">Cost-optimal routing</span>
              </div>
            </div>

            {activeContractHash && (
              <div className="mt-4 p-3 rounded-xl bg-slate-900/80 border border-slate-800">
                <div className="flex items-center justify-between text-xs mb-1">
                  <span className="text-slate-400 flex items-center gap-1.5">
                    <Shield className="h-3.5 w-3.5 text-emerald-400" />
                    Contract SHA-256 Digest
                  </span>
                  <span className="text-[10px] text-emerald-400 bg-emerald-950 px-1.5 py-0.5 rounded border border-emerald-800 font-mono">
                    IMMUTABLE
                  </span>
                </div>
                <div className="font-mono text-[11px] text-slate-300 break-all bg-black/40 p-2 rounded border border-slate-800/60">
                  {activeContractHash}
                </div>
              </div>
            )}
          </div>

          {/* Worker Manifests Stream */}
          <div className="bg-[#0e131f] border border-slate-800/80 rounded-2xl p-5 shadow-xl flex-1">
            <h2 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
              <Layers className="h-4 w-4 text-cyan-400" />
              Worker Manifests ($O(N)$ Linear Context)
            </h2>

            {manifests.length === 0 ? (
              <div className="text-xs text-slate-500 italic py-6 text-center border border-dashed border-slate-800 rounded-xl">
                No worker manifests emitted yet.
              </div>
            ) : (
              <div className="flex flex-col gap-3">
                {manifests.map((m, idx) => (
                  <div
                    key={idx}
                    className="p-3 rounded-xl bg-[#080b12] border border-slate-800 flex flex-col gap-2"
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-cyan-300 font-mono">{m.agent_id}</span>
                      <span className="text-[10px] text-slate-400 font-mono">
                        {m.execution_time_ms.toFixed(1)}ms
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-400 font-mono flex items-center gap-1">
                      <FileCode className="h-3.5 w-3.5 text-slate-500" />
                      {m.files_written.join(", ")}
                    </div>
                    <div className="flex items-center gap-2 text-[10px]">
                      <span className="px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800 font-mono">
                        ✔ AST Pre-check Passed
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Contracts, Zero-Token Verifier & Terminal */}
        <div className="lg:col-span-7 flex flex-col gap-6">
          {/* Synthesized TypeScript/OpenAPI Contract Viewer */}
          <div className="bg-[#0e131f] border border-slate-800/80 rounded-2xl p-5 shadow-xl">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
                <Code className="h-4 w-4 text-cyan-400" />
                Synthesized Hub Contract Specification
              </h2>
              {Object.keys(contracts).length > 0 && (
                <span className="text-xs font-mono text-slate-400">
                  {Object.keys(contracts)[0]}
                </span>
              )}
            </div>

            {Object.keys(contracts).length === 0 ? (
              <div className="text-xs text-slate-500 italic py-10 text-center border border-dashed border-slate-800 rounded-xl">
                Leader agent will synthesize immutable contracts here before worker dispatch.
              </div>
            ) : (
              <div className="bg-[#080b12] border border-slate-800 rounded-xl p-4 overflow-x-auto max-h-64 font-mono text-xs text-slate-300">
                <pre>{contracts[Object.keys(contracts)[0]]?.content}</pre>
              </div>
            )}
          </div>

          {/* Zero-Token Verifier Terminal & AST Slicing */}
          <div className="bg-[#0e131f] border border-slate-800/80 rounded-2xl p-5 shadow-xl">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
                <Terminal className="h-4 w-4 text-emerald-400" />
                Zero-Token Sandbox Verifier Output
              </h2>
              <span className="text-[11px] px-2 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-400 font-mono">
                $0 LLM Token Cost
              </span>
            </div>

            {verifications.length === 0 ? (
              <div className="text-xs text-slate-500 italic py-8 text-center border border-dashed border-slate-800 rounded-xl">
                Compiler verification runs automatically inside the sandbox upon task completion.
              </div>
            ) : (
              <div className="flex flex-col gap-3">
                {verifications.map((v, idx) => (
                  <div
                    key={idx}
                    className={`rounded-xl border p-4 font-mono text-xs ${
                      v.passed
                        ? "bg-emerald-950/20 border-emerald-800/60 text-emerald-300"
                        : "bg-rose-950/20 border-rose-800/60 text-rose-300"
                    }`}
                  >
                    <div className="flex items-center justify-between pb-2 mb-2 border-b border-slate-800">
                      <span className="font-bold flex items-center gap-2">
                        {v.passed ? (
                          <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                        ) : (
                          <AlertTriangle className="h-4 w-4 text-rose-400" />
                        )}
                        Toolchain: {v.compiler_used} (Exit {v.exit_code})
                      </span>
                      <span className="text-slate-400">{v.duration_ms.toFixed(1)}ms</span>
                    </div>

                    {v.ast_error_slice ? (
                      <div className="mt-2 bg-black/60 p-3 rounded border border-rose-900/60 text-rose-200 overflow-x-auto">
                        <span className="text-[10px] text-rose-400 block mb-1 font-sans font-semibold">
                          Targeted AST Line Error Slice (K &le; 2 Loop):
                        </span>
                        <pre className="text-[11px] whitespace-pre-wrap">{v.ast_error_slice}</pre>
                      </div>
                    ) : (
                      <pre className="text-[11px] whitespace-pre-wrap text-slate-300">
                        {v.stdout || v.stderr || "Zero errors. Verification passed clean."}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Unified Git Diff Patch Viewer */}
          {gitPatch && (
            <div className="bg-[#0e131f] border border-slate-800/80 rounded-2xl p-5 shadow-xl">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
                  <GitBranch className="h-4 w-4 text-indigo-400" />
                  Unified Git Patch Output
                </h2>
                <span className="text-xs text-indigo-300 font-mono">SWE-bench Export</span>
              </div>
              <div className="bg-[#080b12] border border-slate-800 rounded-xl p-4 max-h-60 overflow-x-auto font-mono text-xs text-emerald-400">
                <pre>{gitPatch}</pre>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
