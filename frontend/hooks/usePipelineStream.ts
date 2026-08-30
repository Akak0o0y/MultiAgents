"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export interface ContractData {
  contract_path: string;
  content: string;
  sha256_hash: string;
  version: string;
}

export interface WorkerManifest {
  agent_id: string;
  task_id: string;
  active_contract_hash: string;
  files_written: string[];
  ast_exports: string[];
  deterministic_check_passed: boolean;
  execution_time_ms: number;
}

export interface VerificationResult {
  passed: boolean;
  exit_code: number;
  stdout: string;
  stderr: string;
  compiler_used: string;
  duration_ms: number;
  target_file?: string;
  error_line_number?: number;
  ast_error_slice?: string;
}

export interface PipelineEvent {
  node?: string;
  event?: string;
  data?: any;
  timestamp: number;
}

export function usePipelineStream(apiBaseUrl: string = "http://localhost:8000") {
  const [threadId, setThreadId] = useState<string | null>(null);
  const [status, setStatus] = useState<"idle" | "running" | "completed" | "failed">("idle");
  const [events, setEvents] = useState<PipelineEvent[]>([]);
  const [contracts, setContracts] = useState<Record<string, ContractData>>({});
  const [manifests, setManifests] = useState<WorkerManifest[]>([]);
  const [verifications, setVerifications] = useState<VerificationResult[]>([]);
  const [complexityScore, setComplexityScore] = useState<number | null>(null);
  const [modelTier, setModelTier] = useState<string | null>(null);
  const [gitPatch, setGitPatch] = useState<string | null>(null);
  const [activeContractHash, setActiveContractHash] = useState<string | null>(null);

  const eventSourceRef = useRef<EventSource | null>(null);

  const startPipeline = useCallback(
    async (prompt: string, maxRetries: number = 2) => {
      setStatus("running");
      setEvents([]);
      setContracts({});
      setManifests([]);
      setVerifications([]);
      setComplexityScore(null);
      setModelTier(null);
      setGitPatch(null);
      setActiveContractHash(null);

      try {
        const response = await fetch(`${apiBaseUrl}/api/projects/run`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ prompt, max_retries: maxRetries }),
        });

        if (!response.ok) {
          throw new Error(`Server returned ${response.status}`);
        }

        const data = await response.json();
        setThreadId(data.thread_id);

        if (eventSourceRef.current) {
          eventSourceRef.current.close();
        }

        const es = new EventSource(`${apiBaseUrl}/api/projects/${data.thread_id}/stream`);
        eventSourceRef.current = es;

        const handleIncomingEvent = (type: string, rawData: string) => {
          try {
            const parsed = JSON.parse(rawData);
            setEvents((prev) => [...prev, { event: type, data: parsed, timestamp: Date.now() }]);

            if (type === "contract_generated" || parsed?.node === "contract_synthesizer") {
              const contractObj = parsed.output?.contracts;
              if (contractObj) {
                setContracts(contractObj);
              }
              if (parsed.output?.active_contract_hash) {
                setActiveContractHash(parsed.output.active_contract_hash);
              }
            } else if (type === "worker_completed" || parsed?.node === "worker_node") {
              if (parsed.output?.manifests) {
                setManifests(parsed.output.manifests);
              }
            } else if (type === "verification_result" || parsed?.node === "verifier_node") {
              if (parsed.output?.verification_results) {
                setVerifications(parsed.output.verification_results);
              }
            } else if (parsed?.node === "complexity_scorer") {
              if (parsed.output?.complexity_score !== undefined) {
                setComplexityScore(parsed.output.complexity_score);
              }
              if (parsed.output?.model_tier) {
                setModelTier(parsed.output.model_tier);
              }
            } else if (parsed?.node === "finalize_node" || type === "pipeline_finished") {
              if (parsed.output?.git_patch) {
                setGitPatch(parsed.output.git_patch);
              }
              setStatus("completed");
              es.close();
            } else if (type === "pipeline_error") {
              setStatus("failed");
              es.close();
            }
          } catch (err) {
            console.error("Failed to parse SSE payload", err);
          }
        };

        es.addEventListener("contract_generated", (e) => handleIncomingEvent("contract_generated", e.data));
        es.addEventListener("worker_completed", (e) => handleIncomingEvent("worker_completed", e.data));
        es.addEventListener("verification_result", (e) => handleIncomingEvent("verification_result", e.data));
        es.addEventListener("pipeline_finished", (e) => handleIncomingEvent("pipeline_finished", e.data));
        es.addEventListener("pipeline_started", (e) => handleIncomingEvent("pipeline_started", e.data));
        es.addEventListener("pipeline_error", (e) => handleIncomingEvent("pipeline_error", e.data));
        es.addEventListener("node_update", (e) => handleIncomingEvent("node_update", e.data));

        es.onerror = () => {
          if (es.readyState === EventSource.CLOSED) {
            // normal close
          } else {
            console.warn("SSE connection closed or lost.");
          }
        };
      } catch (err) {
        console.error("Failed to initiate pipeline", err);
        setStatus("failed");
      }
    },
    [apiBaseUrl]
  );

  useEffect(() => {
    return () => {
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }
    };
  }, []);

  return {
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
  };
}
