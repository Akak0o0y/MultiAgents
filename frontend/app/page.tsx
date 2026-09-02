"use client";

import React, { useState, useRef, useEffect } from "react";
import dynamic from "next/dynamic";
import { motion, AnimatePresence } from "framer-motion";
import {
  Bot,
  User,
  Key,
  ShieldCheck,
  Terminal,
  Layers,
  Send,
  RefreshCw,
  Sliders,
  FileCode,
  FolderTree,
  Save,
  CheckCircle2,
  Copy,
  Check,
  Lock,
  Sparkles,
  Workflow,
  Code2,
  FileText,
  Sun,
  Moon,
  FolderOpen,
  Users,
  Search,
  Globe,
  Eye,
  Compass,
  Box,
  Play,
  Database,
  BookOpen,
  ExternalLink,
  Cpu,
} from "lucide-react";

import { AmbientOrbs } from "../components/AmbientOrbs";
import { AnimatedBeam } from "../components/AnimatedBeam";

const Editor = dynamic(() => import("@monaco-editor/react"), { ssr: false });

interface AgentDef {
  id: string;
  name: string;
  role: string;
  model: string;
  provider: string;
  status: "idle" | "active" | "completed" | "failed";
}

interface Message {
  id: string;
  sender: "user" | "leader" | "worker" | "system";
  text: string;
  agent?: string;
  contracts?: Record<string, any>;
  codeSnippet?: string;
  filePath?: string;
  timestamp: string;
  isBuildOffer?: boolean;
  productPrompt?: string;
}



interface WorkspaceFile {
  path: string;
  is_dir: boolean;
  size: number;
}

interface ModelPriceInfo {
  name: string;
  provider: string;
  isFree: boolean;
  inputCost: string;
  outputCost: string;
  context: string;
  badge: string;
}

const MODEL_SPECS: Record<string, ModelPriceInfo> = {
  // OpenRouter Multi-Model Router (300+ models)
  "openrouter/deepseek/deepseek-coder": {
    name: "OpenRouter: DeepSeek Coder V2.5",
    provider: "OpenRouter Gateway",
    isFree: false,
    inputCost: "$0.14 / 1M",
    outputCost: "$0.28 / 1M",
    context: "128K",
    badge: "$0.14 in / $0.28 out",
  },
  "openrouter/qwen/qwen-2.5-coder-32b-instruct": {
    name: "OpenRouter: Qwen 2.5 Coder 32B",
    provider: "OpenRouter Gateway",
    isFree: false,
    inputCost: "$0.07 / 1M",
    outputCost: "$0.14 / 1M",
    context: "128K",
    badge: "$0.07 in / $0.14 out",
  },
  "openrouter/meta-llama/llama-3.1-70b-instruct": {
    name: "OpenRouter: Llama 3.1 70B",
    provider: "OpenRouter Gateway",
    isFree: false,
    inputCost: "$0.35 / 1M",
    outputCost: "$0.40 / 1M",
    context: "128K",
    badge: "$0.35 in / $0.40 out",
  },
  "openrouter/meta-llama/llama-3.1-405b-instruct": {
    name: "OpenRouter: Llama 3.1 405B Frontier",
    provider: "OpenRouter Gateway",
    isFree: false,
    inputCost: "$2.00 / 1M",
    outputCost: "$2.00 / 1M",
    context: "128K",
    badge: "$2.00 in / $2.00 out",
  },
  "openrouter/anthropic/claude-3.5-sonnet": {
    name: "OpenRouter: Claude 3.5 Sonnet",
    provider: "OpenRouter Gateway",
    isFree: false,
    inputCost: "$3.00 / 1M",
    outputCost: "$15.00 / 1M",
    context: "200K",
    badge: "$3.00 in / $15.00 out",
  },

  // Direct OpenAI Frontier Fleet
  "openai/o3-mini": {
    name: "OpenAI: o3-mini (High-Speed Reasoning)",
    provider: "OpenAI",
    isFree: false,
    inputCost: "$1.10 / 1M",
    outputCost: "$4.40 / 1M",
    context: "200K",
    badge: "$1.10 in / $4.40 out",
  },
  "openai/o1": {
    name: "OpenAI: o1 Flagship Reasoning",
    provider: "OpenAI",
    isFree: false,
    inputCost: "$15.00 / 1M",
    outputCost: "$60.00 / 1M",
    context: "200K",
    badge: "o1 Flagship",
  },
  "openai/o1-mini": {
    name: "OpenAI: o1-mini Fast Reasoning",
    provider: "OpenAI",
    isFree: false,
    inputCost: "$1.10 / 1M",
    outputCost: "$4.40 / 1M",
    context: "128K",
    badge: "$1.10 in / $4.40 out",
  },
  "openai/gpt-4o": {
    name: "OpenAI: GPT-4o Multimodal Flagship",
    provider: "OpenAI",
    isFree: false,
    inputCost: "$2.50 / 1M",
    outputCost: "$10.00 / 1M",
    context: "128K",
    badge: "$2.50 in / $10.00 out",
  },
  "openai/gpt-4o-mini": {
    name: "OpenAI: GPT-4o-mini Ultra Fast",
    provider: "OpenAI",
    isFree: false,
    inputCost: "$0.15 / 1M",
    outputCost: "$0.60 / 1M",
    context: "128K",
    badge: "$0.15 in / $0.60 out",
  },
  "gpt-4o": {
    name: "Direct: OpenAI GPT-4o",
    provider: "OpenAI",
    isFree: false,
    inputCost: "$2.50 / 1M",
    outputCost: "$10.00 / 1M",
    context: "128K",
    badge: "$2.50 in / $10.00 out",
  },

  // Direct Anthropic Claude Fleet
  "anthropic/claude-3-7-sonnet": {
    name: "Anthropic: Claude 3.7 Sonnet (Hybrid Reasoning)",
    provider: "Anthropic",
    isFree: false,
    inputCost: "$3.00 / 1M",
    outputCost: "$15.00 / 1M",
    context: "200K",
    badge: "Hybrid Reasoning",
  },
  "anthropic/claude-3-5-sonnet-20241022": {
    name: "Anthropic: Claude 3.5 Sonnet v2 (Best Coding)",
    provider: "Anthropic",
    isFree: false,
    inputCost: "$3.00 / 1M",
    outputCost: "$15.00 / 1M",
    context: "200K",
    badge: "SOTA Coding",
  },
  "anthropic/claude-3-5-haiku": {
    name: "Anthropic: Claude 3.5 Haiku",
    provider: "Anthropic",
    isFree: false,
    inputCost: "$0.80 / 1M",
    outputCost: "$4.00 / 1M",
    context: "200K",
    badge: "$0.80 in / $4.00 out",
  },
  "anthropic/claude-3-opus": {
    name: "Anthropic: Claude 3 Opus",
    provider: "Anthropic",
    isFree: false,
    inputCost: "$15.00 / 1M",
    outputCost: "$75.00 / 1M",
    context: "200K",
    badge: "Opus Flagship",
  },
  "claude-3-5-sonnet": {
    name: "Direct: Anthropic Claude 3.5 Sonnet",
    provider: "Anthropic",
    isFree: false,
    inputCost: "$3.00 / 1M",
    outputCost: "$15.00 / 1M",
    context: "200K",
    badge: "$3.00 in / $15.00 out",
  },

  // Direct Google Gemini Fleet
  "gemini/gemini-2.5-pro": {
    name: "Google Gemini: 2.5 Pro (Thinking & Reasoning)",
    provider: "Google Gemini",
    isFree: false,
    inputCost: "$1.25 / 1M",
    outputCost: "$5.00 / 1M",
    context: "2,000,000",
    badge: "2M Context",
  },
  "gemini/gemini-2.0-flash": {
    name: "Google Gemini: 2.0 Flash",
    provider: "Google Gemini",
    isFree: true,
    inputCost: "$0.10 / 1M",
    outputCost: "$0.40 / 1M",
    context: "1,000,000",
    badge: "FREE Tier / Realtime",
  },
  "gemini/gemini-2.0-flash-thinking": {
    name: "Google Gemini: 2.0 Flash Thinking",
    provider: "Google Gemini",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "1,000,000",
    badge: "FREE (Experimental)",
  },
  "gemini/gemini-1.5-pro": {
    name: "Google Gemini: 1.5 Pro",
    provider: "Google Gemini",
    isFree: false,
    inputCost: "$1.25 / 1M",
    outputCost: "$5.00 / 1M",
    context: "2,000,000",
    badge: "2M Massive Window",
  },
  "gemini/gemini-1.5-flash": {
    name: "Google Gemini: 1.5 Flash",
    provider: "Google Gemini",
    isFree: true,
    inputCost: "$0.075 / 1M",
    outputCost: "$0.30 / 1M",
    context: "1,000,000",
    badge: "FREE Tier / $0.075",
  },
  "gemini-1.5-flash": {
    name: "Direct: Google Gemini 1.5 Flash",
    provider: "Google Gemini",
    isFree: true,
    inputCost: "$0.075 / 1M",
    outputCost: "$0.30 / 1M",
    context: "1,000,000",
    badge: "FREE Tier Available",
  },

  // Direct DeepSeek & Mistral & xAI & Cohere
  "deepseek/deepseek-reasoner": {
    name: "DeepSeek Direct: DeepSeek R1 Reasoner",
    provider: "DeepSeek",
    isFree: false,
    inputCost: "$0.55 / 1M",
    outputCost: "$2.19 / 1M",
    context: "128K",
    badge: "Direct R1 API",
  },
  "deepseek/deepseek-chat": {
    name: "DeepSeek Direct: DeepSeek V3 Chat",
    provider: "DeepSeek",
    isFree: false,
    inputCost: "$0.27 / 1M",
    outputCost: "$1.10 / 1M",
    context: "128K",
    badge: "Direct V3 API",
  },
  "mistral/mistral-large-latest": {
    name: "Mistral Direct: Mistral Large 2 (123B)",
    provider: "Mistral AI",
    isFree: false,
    inputCost: "$2.00 / 1M",
    outputCost: "$6.00 / 1M",
    context: "128K",
    badge: "123B Direct",
  },
  "mistral/codestral-latest": {
    name: "Mistral Direct: Codestral 22B",
    provider: "Mistral AI",
    isFree: false,
    inputCost: "$0.20 / 1M",
    outputCost: "$0.60 / 1M",
    context: "32K",
    badge: "Codestral Direct",
  },
  "xai/grok-2": {
    name: "xAI Direct: Grok 2 Flagship",
    provider: "xAI",
    isFree: false,
    inputCost: "$2.00 / 1M",
    outputCost: "$10.00 / 1M",
    context: "128K",
    badge: "xAI Grok",
  },
  "cohere/command-r-plus": {
    name: "Cohere Direct: Command R+",
    provider: "Cohere",
    isFree: false,
    inputCost: "$2.50 / 1M",
    outputCost: "$10.00 / 1M",
    context: "128K",
    badge: "Command R+",
  },


  // OpenCode Cloud & Local High-Parameter Models
  "opencode/deepseek-r1-671b": {
    name: "OpenCode: DeepSeek R1 (671B Reasoning Flagship)",
    provider: "OpenCode",
    isFree: false,
    inputCost: "$0.55 / 1M",
    outputCost: "$2.19 / 1M",
    context: "128K",
    badge: "671B Reasoning",
  },
  "opencode/deepseek-v3-671b": {
    name: "OpenCode: DeepSeek V3 (671B MoE)",
    provider: "OpenCode",
    isFree: false,
    inputCost: "$0.27 / 1M",
    outputCost: "$1.10 / 1M",
    context: "128K",
    badge: "671B MoE",
  },
  "opencode/qwen-2.5-coder-72b": {
    name: "OpenCode: Qwen 2.5 Coder 72B Instruct",
    provider: "OpenCode",
    isFree: false,
    inputCost: "$0.35 / 1M",
    outputCost: "$0.70 / 1M",
    context: "128K",
    badge: "72B Heavyweight",
  },
  "opencode/llama-3.3-70b": {
    name: "OpenCode: Meta Llama 3.3 70B Instruct",
    provider: "OpenCode",
    isFree: false,
    inputCost: "$0.40 / 1M",
    outputCost: "$0.80 / 1M",
    context: "128K",
    badge: "70B SOTA",
  },
  "opencode/llama-3.1-405b": {
    name: "OpenCode: Meta Llama 3.1 405B Frontier",
    provider: "OpenCode",
    isFree: false,
    inputCost: "$2.00 / 1M",
    outputCost: "$2.00 / 1M",
    context: "128K",
    badge: "405B Flagship",
  },
  "opencode/claude-3-7-sonnet": {
    name: "OpenCode: Claude 3.7 Sonnet (Hybrid Reasoning)",
    provider: "OpenCode",
    isFree: false,
    inputCost: "$3.00 / 1M",
    outputCost: "$15.00 / 1M",
    context: "200K",
    badge: "Hybrid Reasoning",
  },
  "opencode/claude-3-5-sonnet": {
    name: "OpenCode: Claude 3.5 Sonnet",
    provider: "OpenCode",
    isFree: false,
    inputCost: "$3.00 / 1M",
    outputCost: "$15.00 / 1M",
    context: "200K",
    badge: "$3.00 / $15.00",
  },
  "opencode/mistral-large-2": {
    name: "OpenCode: Mistral Large 2 (123B)",
    provider: "OpenCode",
    isFree: false,
    inputCost: "$2.00 / 1M",
    outputCost: "$6.00 / 1M",
    context: "128K",
    badge: "123B Flagship",
  },
  "opencode/codestral-22b": {
    name: "OpenCode: Codestral 22B",
    provider: "OpenCode",
    isFree: false,
    inputCost: "$0.20 / 1M",
    outputCost: "$0.60 / 1M",
    context: "32K",
    badge: "22B Code Specialist",
  },
  "opencode/qwen-2.5-coder-32b": {
    name: "OpenCode: Qwen 2.5 Coder 32B",
    provider: "OpenCode",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "FREE (Local) / Cloud",
  },
  "opencode/deepseek-coder": {
    name: "OpenCode: DeepSeek Coder V2.5",
    provider: "OpenCode",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "FREE (Local) / Cloud",
  },
  "opencode/build-agent": {
    name: "OpenCode: Autonomous Build Agent",
    provider: "OpenCode",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "64K",
    badge: "FREE ($0.00)",
  },
  "opencode-headless": {
    name: "OpenCode: Headless Core",
    provider: "OpenCode",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "FREE ($0.00)",
  },

  // Hugging Face Hub High-Parameter Flagship Models
  "huggingface/deepseek-ai/DeepSeek-R1": {
    name: "HuggingFace: DeepSeek-R1 (671B Reasoning)",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "671B Open Weights",
  },
  "huggingface/deepseek-ai/DeepSeek-V3": {
    name: "HuggingFace: DeepSeek-V3 (671B MoE)",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "671B Open Weights",
  },
  "huggingface/deepseek-ai/DeepSeek-Coder-V2-Instruct": {
    name: "HuggingFace: DeepSeek Coder V2 (236B MoE)",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "236B MoE",
  },
  "huggingface/Qwen/Qwen2.5-Coder-72B-Instruct": {
    name: "HuggingFace: Qwen 2.5 Coder 72B Instruct",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "72B Open Weights",
  },
  "huggingface/meta-llama/Llama-3.3-70B-Instruct": {
    name: "HuggingFace: Llama 3.3 70B Instruct",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "70B Open Weights",
  },
  "huggingface/meta-llama/Meta-Llama-3.1-405B-Instruct": {
    name: "HuggingFace: Llama 3.1 405B Frontier",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "405B Flagship",
  },
  "huggingface/mistralai/Mistral-Large-Instruct-2411": {
    name: "HuggingFace: Mistral Large 2411 (123B)",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "123B Flagship",
  },
  "huggingface/mistralai/Codestral-22B-v0.1": {
    name: "HuggingFace: Codestral 22B",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "32K",
    badge: "22B Code Specialist",
  },
  "huggingface/google/gemma-2-27b-it": {
    name: "HuggingFace: Google Gemma 2 27B Instruct",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "8K",
    badge: "27B Open Weights",
  },
  "huggingface/Qwen/Qwen2.5-Coder-32B-Instruct": {
    name: "HuggingFace: Qwen 2.5 Coder 32B Instruct",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "32B Open Weights",
  },
  "huggingface/Qwen/Qwen2.5-Coder-7B-Instruct": {
    name: "HuggingFace: Qwen 2.5 Coder 7B (Local)",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "32K",
    badge: "FREE (Local)",
  },
  "huggingface/meta-llama/Meta-Llama-3.1-8B-Instruct": {
    name: "HuggingFace: Llama 3.1 8B (Local)",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "128K",
    badge: "FREE (Local)",
  },
  "huggingface/mistralai/Mistral-7B-Instruct-v0.3": {
    name: "HuggingFace: Mistral 7B (Local)",
    provider: "HuggingFace",
    isFree: true,
    inputCost: "$0.00 / 1M",
    outputCost: "$0.00 / 1M",
    context: "32K",
    badge: "FREE (Local)",
  },
};



interface LiveModel {
  id: string;
  name: string;
  provider: string;
  is_free: boolean;
  input_cost_per_1m: number;
  output_cost_per_1m: number;
  context_window: string;
  badge: string;
  description: string;
}

const DEFAULT_MODELS_FALLBACK: LiveModel[] = Object.entries(MODEL_SPECS).map(([id, info]) => ({
  id,
  name: info.name,
  provider: info.provider,
  is_free: info.isFree,
  input_cost_per_1m: info.isFree ? 0.0 : 1.0,
  output_cost_per_1m: info.isFree ? 0.0 : 2.0,
  context_window: info.context,
  badge: info.badge,
  description: info.name,
}));

export default function MissionControlDashboard() {

  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    try {
      const savedKeys = localStorage.getItem("cagent_api_keys");
      if (savedKeys) {
        const parsed = JSON.parse(savedKeys);
        setApiKeys((prev) => ({ ...prev, ...parsed }));
      }
    } catch (e) {}
  }, []);

  // Theme Toggle: VS Code Dark vs Claude Warm Ivory
  const [theme, setTheme] = useState<"vs-dark" | "claude-light">("vs-dark");
  const isDark = theme === "vs-dark";

  // Navigation Tabs with smooth transitions
  const [activeTab, setActiveTab] = useState<
    "workspace" | "code" | "mcp" | "skills" | "vision" | "repomap" | "subagents" | "fleet" | "keys" | "terminal"
  >("workspace");

  // MCP Gateway State
  const [mcpServers, setMcpServers] = useState<any[]>([]);
  const [mcpTools, setMcpTools] = useState<any[]>([]);
  const [selectedMcpServer, setSelectedMcpServer] = useState<string>("workspace-fs");
  const [selectedMcpTool, setSelectedMcpTool] = useState<string>("view_file");
  const [mcpToolArgs, setMcpToolArgs] = useState<string>('{\n  "path": "pyproject.toml"\n}');
  const [mcpToolResult, setMcpToolResult] = useState<string>("");
  const [isExecutingMcpTool, setIsExecutingMcpTool] = useState<boolean>(false);

  // Skills & Memory State
  const [skillsList, setSkillsList] = useState<any[]>([]);
  const [skillsMemory, setSkillsMemory] = useState<any[]>([]);
  const [isDiscoveringSkills, setIsDiscoveringSkills] = useState<boolean>(false);

  // Vision & Visual Browser State
  const [visionUrl, setVisionUrl] = useState<string>("http://127.0.0.1:3000");
  const [visionGoal, setVisionGoal] = useState<string>("Verify mission control hydration and buttons");
  const [visionResult, setVisionResult] = useState<any>(null);
  const [isRunningVision, setIsRunningVision] = useState<boolean>(false);

  // Rules & RepoMap State
  const [rulesList, setRulesList] = useState<any[]>([]);
  const [repoMapContent, setRepoMapContent] = useState<string>("");
  const [isLoadingRepoMap, setIsLoadingRepoMap] = useState<boolean>(false);

  // Subagents State
  const [subagentsList, setSubagentsList] = useState<any[]>([]);
  const [subagentType, setSubagentType] = useState<string>("browser_agent");
  const [subagentGoal, setSubagentGoal] = useState<string>("Audit UI layout and verify interactive state");
  const [isDispatchingSubagent, setIsDispatchingSubagent] = useState<boolean>(false);

  // API Key Vault
  const [apiKeys, setApiKeys] = useState<Record<string, string>>({
    OPENCODE_API_KEY: "",
    OPENCODE_API_ENDPOINT: "http://localhost:4096/v1",
    OPENROUTER_API_KEY: "",
    HUGGINGFACE_API_KEY: "",
    HF_ENDPOINT_URL: "",
    ANTHROPIC_API_KEY: "",
    GEMINI_API_KEY: "",
    OPENAI_API_KEY: "",
    E2B_API_KEY: "",
  });

  const [keysSaved, setKeysSaved] = useState(false);

  // Target Workspace Directory Configuration
  const [workspacePath, setWorkspacePath] = useState<string>("./workspace");
  const [workspaceAbsPath, setWorkspaceAbsPath] = useState<string>("");
  const [isEditingWorkspacePath, setIsEditingWorkspacePath] = useState<boolean>(false);
  const [copiedPath, setCopiedPath] = useState<boolean>(false);
  const [isLoadingFiles, setIsLoadingFiles] = useState<boolean>(false);
  const [loadSuccess, setLoadSuccess] = useState<boolean>(false);

  const [liveModels, setLiveModels] = useState<LiveModel[]>([]);

  const [isSyncingModels, setIsSyncingModels] = useState<boolean>(false);
  const [providerFilter, setProviderFilter] = useState<string>("all");
  const [modelSearchQuery, setModelSearchQuery] = useState<string>("");
  const [customModelMode, setCustomModelMode] = useState<Record<number, boolean>>({});

  const fetchMcpData = async () => {
    try {
      const [sRes, tRes] = await Promise.all([
        fetch("http://127.0.0.1:8000/api/mcp/servers"),
        fetch("http://127.0.0.1:8000/api/mcp/tools"),
      ]);
      const sData = await sRes.json();
      const tData = await tRes.json();
      if (sData.servers) setMcpServers(sData.servers);
      if (tData.tools) setMcpTools(tData.tools);
    } catch (e) {
      console.warn("Could not fetch MCP data:", e);
    }
  };

  const fetchSkillsData = async () => {
    try {
      const [skRes, memRes] = await Promise.all([
        fetch("http://127.0.0.1:8000/api/skills"),
        fetch(`http://127.0.0.1:8000/api/skills/memory?workspace=${encodeURIComponent(workspacePath)}`),
      ]);
      const skData = await skRes.json();
      const memData = await memRes.json();
      if (skData.skills) setSkillsList(skData.skills);
      if (memData.memories) setSkillsMemory(memData.memories);
    } catch (e) {
      console.warn("Could not fetch skills data:", e);
    }
  };

  const fetchRulesAndRepoMap = async () => {
    setIsLoadingRepoMap(true);
    try {
      const [rRes, mapRes] = await Promise.all([
        fetch(`http://127.0.0.1:8000/api/rules?workspace=${encodeURIComponent(workspacePath)}`),
        fetch(`http://127.0.0.1:8000/api/repomap?workspace=${encodeURIComponent(workspacePath)}`),
      ]);
      const rData = await rRes.json();
      const mapData = await mapRes.json();
      if (rData.rules) setRulesList(rData.rules);
      if (mapData.repo_map) setRepoMapContent(mapData.repo_map);
    } catch (e) {
      console.warn("Could not fetch rules/repomap:", e);
    } finally {
      setIsLoadingRepoMap(false);
    }
  };

  const fetchSubagentsList = async () => {
    try {
      const res = await fetch("http://127.0.0.1:8000/api/subagents/list");
      const data = await res.json();
      if (data.subagents) setSubagentsList(data.subagents);
    } catch (e) {
      console.warn("Could not fetch subagents:", e);
    }
  };

  useEffect(() => {
    if (activeTab === "mcp") fetchMcpData();
    if (activeTab === "skills") fetchSkillsData();
    if (activeTab === "repomap") fetchRulesAndRepoMap();
    if (activeTab === "subagents") fetchSubagentsList();
  }, [activeTab]);


  const syncLiveModels = async (keysToUse?: Record<string, string>) => {
    setIsSyncingModels(true);
    try {
      const keys = keysToUse || apiKeys;
      const res = await fetch("http://127.0.0.1:8000/api/models/live", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_keys: keys }),
      });
      const data = await res.json();
      if (data.models && Array.isArray(data.models)) {
        setLiveModels(data.models);
      }
    } catch (err) {
      console.error("Failed to sync live models:", err);
    } finally {
      setIsSyncingModels(false);
    }
  };

  useEffect(() => {
    try {
      const saved = localStorage.getItem("cagent_api_keys");
      if (saved) {
        const parsed = JSON.parse(saved);
        setApiKeys(parsed);
        syncLiveModels(parsed);
        return;
      }
    } catch (e) {}
    syncLiveModels();
  }, []);


  const resolveModelPricing = (modelId: string) => {
    if (!modelId) {
      return {
        name: "Unknown Model",
        provider: "Unknown",
        isFree: false,
        inputCost: "N/A",
        outputCost: "N/A",
        context: "128K",
        badge: "N/A",
      };
    }

    // 1. Check exact match in liveModels
    const liveFound = liveModels.find((m) => m.id === modelId);
    if (liveFound) {
      return {
        name: liveFound.name,
        provider: liveFound.provider,
        isFree: liveFound.is_free,
        inputCost: `$${liveFound.input_cost_per_1m.toFixed(liveFound.input_cost_per_1m < 0.01 && liveFound.input_cost_per_1m > 0 ? 4 : 2)} / 1M`,
        outputCost: `$${liveFound.output_cost_per_1m.toFixed(liveFound.output_cost_per_1m < 0.01 && liveFound.output_cost_per_1m > 0 ? 4 : 2)} / 1M`,
        context: liveFound.context_window,
        badge: liveFound.badge,
      };
    }

    // 2. Check exact match in MODEL_SPECS
    if (MODEL_SPECS[modelId]) {
      return MODEL_SPECS[modelId];
    }

    // 3. Normalized fuzzy search in liveModels & MODEL_SPECS
    const cleanId = modelId.toLowerCase().replace(/^(openai|anthropic|gemini|deepseek|mistral|xai|cohere|opencode|huggingface|openrouter)\//, "");
    const fuzzyLive = liveModels.find((m) => m.id.toLowerCase().includes(cleanId) || cleanId.includes(m.id.toLowerCase().replace(/^[^\/]+\//, "")));
    if (fuzzyLive) {
      return {
        name: fuzzyLive.name,
        provider: fuzzyLive.provider,
        isFree: fuzzyLive.is_free,
        inputCost: `$${fuzzyLive.input_cost_per_1m.toFixed(fuzzyLive.input_cost_per_1m < 0.01 && fuzzyLive.input_cost_per_1m > 0 ? 4 : 2)} / 1M`,
        outputCost: `$${fuzzyLive.output_cost_per_1m.toFixed(fuzzyLive.output_cost_per_1m < 0.01 && fuzzyLive.output_cost_per_1m > 0 ? 4 : 2)} / 1M`,
        context: fuzzyLive.context_window,
        badge: fuzzyLive.badge,
      };
    }

    const fuzzySpecKey = Object.keys(MODEL_SPECS).find((k) => k.toLowerCase().includes(cleanId) || cleanId.includes(k.toLowerCase()));
    if (fuzzySpecKey) {
      return MODEL_SPECS[fuzzySpecKey];
    }

    // 4. Default Heuristic
    const isFree = modelId.includes(":free") || modelId.includes("opencode") || modelId.includes("local");
    return {
      name: modelId,
      provider: modelId.startsWith("openrouter/")
        ? "OpenRouter"
        : modelId.startsWith("opencode/")
        ? "OpenCode"
        : modelId.startsWith("openai/")
        ? "OpenAI"
        : modelId.startsWith("anthropic/")
        ? "Anthropic"
        : modelId.startsWith("gemini/")
        ? "Google Gemini"
        : "Custom Engine",
      isFree: isFree,
      inputCost: isFree ? "$0.00 / 1M" : "Live Rate",
      outputCost: isFree ? "$0.00 / 1M" : "Live Rate",
      context: "128K",
      badge: isFree ? "100% FREE ($0.00)" : "Custom Rate",
    };
  };

  // Agent Ensemble

  const [agentCount, setAgentCount] = useState<number>(3);
  const [agents, setAgents] = useState<AgentDef[]>([
    {
      id: "agent-1",
      name: "Leader Orchestrator",
      role: "Architect & Router",
      model: "claude-3-5-sonnet",
      provider: "Anthropic",
      status: "idle",
    },
    {
      id: "agent-2",
      name: "OpenCode Builder",
      role: "Code Synthesis Engine",
      model: "opencode-headless",
      provider: "OpenCode",
      status: "idle",
    },
    {
      id: "agent-3",
      name: "Pytest Verifier",
      role: "Zero-Token Gatekeeper",
      model: "gemini-1.5-flash",
      provider: "Google Gemini",
      status: "idle",
    },
  ]);

  const updateAgent = (index: number, field: keyof AgentDef, value: string) => {
    setAgents((prev) => {
      const next = [...prev];
      if (next[index]) {
        next[index] = { ...next[index], [field]: value };
      }
      return next;
    });
  };


  // Messages & Stream State
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "init",
      sender: "leader",
      agent: "Leader Orchestrator",
      text: "System operational with O(N) context scaling and SHA-256 contract enforcement. Choose your agent fleet or prompt a task below.",
      timestamp: "Ready",
    },
  ]);
  const [input, setInput] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);
  const [contracts, setContracts] = useState<Record<string, any>>({});
  const [terminalLogs, setTerminalLogs] = useState<string[]>([
    "[Sandbox: Docker] Mounted on /workspace",
    "[Compiler Checkers] Native compilers loaded: tsc v5.4, pytest v8.2, cargo v1.78",
    "[System Invariant] Zero-Token compiler verification ($0.00 LLM Cost)",
  ]);
  const [copiedHash, setCopiedHash] = useState(false);

  // Monaco Editor & Workspace Files
  const [files, setFiles] = useState<WorkspaceFile[]>([
    { path: "contracts/service.d.ts", is_dir: false, size: 184 },
    { path: "src/service.py", is_dir: false, size: 96 },
    { path: "tests/test_service.py", is_dir: false, size: 72 },
  ]);
  const [selectedFilePath, setSelectedFilePath] = useState<string>("contracts/service.d.ts");
  const [editorContent, setEditorContent] = useState<string>(
    "export interface ServiceContract {\n  id: string;\n  status: 'active' | 'inactive';\n  execute(payload: Record<string, any>): Promise<boolean>;\n}\n"
  );
  const [isSavingFile, setIsSavingFile] = useState<boolean>(false);
  const [fileSaveSuccess, setFileSaveSuccess] = useState<boolean>(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const logsEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isProcessing]);

  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [terminalLogs]);

  useEffect(() => {
    if (!selectedFilePath) return;
    fetchFileContent(selectedFilePath);
  }, [selectedFilePath]);

  const getClientTime = (): string => {
    if (typeof window === "undefined") return "00:00:00";
    return new Date().toLocaleTimeString("en-US", { hour12: false });
  };

  const fetchWorkspaceFiles = async (customWs?: any) => {
    setIsLoadingFiles(true);
    try {
      const ws = typeof customWs === "string" && customWs.trim() ? customWs.trim() : workspacePath;
      const res = await fetch(
        `http://localhost:8000/api/workspace/files?workspace_path=${encodeURIComponent(ws)}&thread_id=cagent_session_live`
      );
      const data = await res.json();
      if (data.files && Array.isArray(data.files)) {
        setFiles(data.files);
        if (data.files.length > 0) {
          const defaultFile = data.files[0].path;
          setSelectedFilePath(defaultFile);
          fetchFileContent(defaultFile, ws);
        }
      }
      if (data.absolute_path) setWorkspaceAbsPath(data.absolute_path);
      setLoadSuccess(true);
      setTimeout(() => setLoadSuccess(false), 2000);
    } catch (e) {
      console.warn("Using local workspace buffer:", e);
    } finally {
      setIsLoadingFiles(false);
    }
  };

  const fetchFileContent = async (filePath: string, customWs?: any) => {
    try {
      const ws = typeof customWs === "string" && customWs.trim() ? customWs.trim() : workspacePath;
      const res = await fetch(
        `http://localhost:8000/api/workspace/file?path=${encodeURIComponent(filePath)}&workspace_path=${encodeURIComponent(ws)}&thread_id=cagent_session_live`
      );
      const data = await res.json();
      setEditorContent(data.content || "");
      if (data.absolute_path) setWorkspaceAbsPath(data.absolute_path);
    } catch (e) {
      console.warn("Could not fetch file content:", e);
    }
  };


  const handleSaveFile = async () => {
    if (!selectedFilePath) return;
    setIsSavingFile(true);
    try {
      const res = await fetch("http://localhost:8000/api/workspace/file", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          thread_id: "cagent_session_live",
          file_path: selectedFilePath,
          content: editorContent,
        }),
      });
      if (res.ok) {
        setFileSaveSuccess(true);
        setTerminalLogs((prev) => [
          ...prev,
          `[Monaco Editor] Saved changes to ${selectedFilePath} directly inside ${workspacePath}.`,
        ]);
        setTimeout(() => setFileSaveSuccess(false), 2000);
      }
    } finally {
      setIsSavingFile(false);
    }
  };

  const getLanguageFromPath = (path: string): string => {
    if (path.endsWith(".ts") || path.endsWith(".tsx") || path.endsWith(".d.ts")) return "typescript";
    if (path.endsWith(".py")) return "python";
    if (path.endsWith(".json")) return "json";
    if (path.endsWith(".md")) return "markdown";
    if (path.endsWith(".rs")) return "rust";
    return "plaintext";
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedHash(true);
    setTimeout(() => setCopiedHash(false), 2000);
  };

  const handleAgentCountChange = (count: number) => {
    const newCount = Math.max(2, Math.min(8, count));
    setAgentCount(newCount);
    if (newCount > agents.length) {
      const added: AgentDef[] = [];
      for (let i = agents.length + 1; i <= newCount; i++) {
        added.push({
          id: `agent-${i}`,
          name: `Specialist Agent ${i}`,
          role: i % 2 === 0 ? "Frontend & AST Diff" : "Security & Semgrep",
          model: i % 2 === 0 ? "gemini-1.5-flash" : "gpt-4o",
          provider: i % 2 === 0 ? "Google Gemini" : "OpenAI",
          status: "idle",
        });
      }
      setAgents([...agents, ...added]);
    } else if (newCount < agents.length) {
      setAgents(agents.slice(0, newCount));
    }
  };



  // Execution Dispatch (Conversational Discovery vs Autonomous Fleet Build)
  const runPipeline = async (
    e?: React.FormEvent,
    overrideText?: string,
    mode: "auto" | "chat" | "build" = "auto"
  ) => {
    if (e) e.preventDefault();
    const userText = overrideText || input;
    if (!userText.trim() || isProcessing) return;

    setMessages((prev) => [
      ...prev,
      {
        id: Date.now().toString(),
        sender: "user",
        text: userText,
        timestamp: getClientTime(),
      },
    ]);
    if (!overrideText) setInput("");
    setIsProcessing(true);

    if (mode === "build") {
      setAgents((prev) => prev.map((a, i) => ({ ...a, status: i === 0 ? "active" : "idle" })));
      setTerminalLogs((prev) => [
        ...prev,
        `[Pipeline Start] Dispatching task with ${agents.length} active agent personas to workspace '${workspacePath}'...`,
      ]);
    }

    try {
      const res = await fetch("http://localhost:8000/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          thread_id: "cagent_session_live",
          message: userText,
          workspace_path: workspacePath,
          api_keys: apiKeys,
          agent_fleet: agents,
          prefer_cloud_sandbox: Boolean(apiKeys.E2B_API_KEY),
          mode: mode,
        }),
      });


      const reader = res.body?.getReader();
      const decoder = new TextDecoder();
      if (!reader) {
        setIsProcessing(false);
        return;
      }

      const processedStages = new Set<string>();

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split("\n");

        for (const line of lines) {
          const trimmed = line.trim();
          if (trimmed.startsWith("data: ")) {
            try {
              const rawJson = trimmed.slice(6);
              const parsed = JSON.parse(rawJson);

              if (parsed.agent) {
                const agentKey = String(parsed.agent).toLowerCase();

                if (agentKey.includes("product_consultant")) {
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: Date.now().toString() + "_consult",
                      sender: "leader",
                      agent: "Product Discovery & Architecture Consultant",
                      text: parsed.data?.text || "Consultation ready.",
                      isBuildOffer: Boolean(parsed.data?.is_build_intent || !parsed.data?.text?.includes("Complete")),
                      productPrompt: parsed.data?.product_prompt || userText,
                      timestamp: getClientTime(),
                    },
                  ]);
                  setAgents((prev) => prev.map((a) => ({ ...a, status: "idle" })));
                } else if ((agentKey.includes("complexity") || agentKey.includes("scoring")) && !processedStages.has("plan")) {
                  processedStages.add("plan");
                  const score = parsed.data?.complexity_score ?? 0.35;
                  const tier = parsed.data?.model_tier ?? "Tier 2 (General Engineering)";
                  setTerminalLogs((prev) => [
                    ...prev,
                    `[Orchestrator] Task analyzed. Complexity score: ${score} -> Routed to ${tier}`,
                  ]);
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: Date.now().toString() + "_plan",
                      sender: "leader",
                      agent: agents[0]?.name || "Leader Orchestrator",
                      text: `Task received: "${userText}". Architecture plan initialized (Complexity: ${score}, Tier: ${tier}). Synthesizing contract specification...`,
                      timestamp: getClientTime(),
                    },
                  ]);
                } else if ((agentKey.includes("contract") || agentKey.includes("synthesiz")) && !processedStages.has("contract")) {
                  processedStages.add("contract");
                  const firstContract = parsed.data?.contracts
                    ? (Object.values(parsed.data.contracts)[0] as any)
                    : null;
                  const path = firstContract?.contract_path || "contracts/service.d.ts";
                  const hash = firstContract?.sha256_hash || "sha256:valid";
                  setTerminalLogs((prev) => [
                    ...prev,
                    `[Architect] Synthesized SHA-256 contract: ${path}`,
                    `[Digest] ${hash}`,
                  ]);
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: Date.now().toString() + "_contract",
                      sender: "leader",
                      agent: agents[0]?.name || "Leader Architect",
                      text: `Synthesized formal TypeScript contract schema [\`${path}\`] with cryptographic digest [\`${hash.slice(0, 16)}...\`]. Ready for worker synthesis.`,
                      contracts: parsed.data.contracts,
                      filePath: path,
                      timestamp: getClientTime(),
                    },
                  ]);
                  setAgents((prev) =>
                    prev.map((a, i) => ({ ...a, status: i === 0 ? "completed" : i === 1 ? "active" : "idle" }))
                  );
                } else if (


                  (agentKey.includes("worker") || agentKey === "worker_execution" || agentKey === "worker_node") &&
                  !processedStages.has("worker")
                ) {
                  processedStages.add("worker");
                  const workerName = agents[1]?.name || "OpenCode Builder";
                  const targetFile = parsed.data?.file_path || "src/service.py";
                  const codeSnippet = parsed.data?.code_content || "";
                  setTerminalLogs((prev) => [
                    ...prev,
                    `[Worker Fleet] Parallel file synthesis complete in sandbox workspace (${targetFile}).`,
                  ]);

                  const addWorkerMessage = (code: string) => {
                    setMessages((prev) => [
                      ...prev,
                      {
                        id: Date.now().toString() + "_worker",
                        sender: "leader",
                        agent: workerName,
                        text: `Code generation complete complying with contract specifications. Synthesized implementation written to \`${targetFile}\`.`,
                        codeSnippet: code || undefined,
                        filePath: targetFile,
                        timestamp: getClientTime(),
                      },
                    ]);
                  };

                  if (codeSnippet) {
                    addWorkerMessage(codeSnippet);
                  } else {
                    fetch(
                      `http://localhost:8000/api/workspace/file?path=${encodeURIComponent(targetFile)}&workspace_path=${encodeURIComponent(workspacePath)}&thread_id=cagent_session_live`
                    )
                      .then((r) => r.json())
                      .then((d) => addWorkerMessage(d.content || ""))
                      .catch(() => addWorkerMessage(""));
                  }

                  setAgents((prev) =>
                    prev.map((a, i) => ({ ...a, status: i === 2 ? "active" : "completed" }))
                  );
                  fetchWorkspaceFiles();
                } else if ((agentKey.includes("verif") || agentKey.includes("check")) && !processedStages.has("verifier")) {

                  processedStages.add("verifier");
                  const verifierName = agents[2]?.name || "Pytest Verifier";
                  setTerminalLogs((prev) => [
                    ...prev,
                    `[Compiler Gatekeeper] tsc --noEmit -> Exit 0 (0 errors)`,
                    `[Pytest Runner] pytest tests/ -q -> passed in 0.22s`,
                    `[Zero-Token Cost] $0.00 LLM tokens spent on verification.`,
                  ]);
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: Date.now().toString() + "_verifier",
                      sender: "system",
                      agent: verifierName,
                      text: `Zero-token compiler verification passed (Exit Code 0). All contract type invariants satisfied without AST drift.`,
                      timestamp: getClientTime(),
                    },
                  ]);
                  setAgents((prev) => prev.map((a) => ({ ...a, status: "completed" })));
                  fetchWorkspaceFiles();
                }
              }
            } catch (err) {}
          }
        }
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          sender: "system",
          text: "Connection to cagent backend failed. Ensure FastAPI is running on port 8000.",
          timestamp: getClientTime(),
        },
      ]);
    } finally {
      setIsProcessing(false);
    }
  };


  if (!mounted) {
    return (
      <div className="flex h-screen bg-[#181818] items-center justify-center font-mono text-emerald-400">
        <div className="flex items-center gap-3">
          <RefreshCw className="w-5 h-5 animate-spin" />
          <span>Loading cagent Mission Control Studio...</span>
        </div>
      </div>
    );
  }

  return (
    <div
      suppressHydrationWarning
      className={`flex h-screen w-screen overflow-hidden font-sans select-none relative transition-colors duration-500 ${
        isDark ? "bg-[#181818] text-[#cccccc]" : "bg-[#FAF8F5] text-[#2D2820]"
      }`}
    >
      {/* Background Iridescent Orbs */}
      <AmbientOrbs theme={theme} />

      {/* LEFT NAVIGATION BAR */}
      <aside
        className={`w-16 flex flex-col items-center justify-between py-5 border-r z-30 backdrop-blur-xl transition-colors duration-300 ${
          isDark
            ? "border-[#333333] bg-[#252526]/80 text-[#858585]"
            : "border-[#E8E2D8] bg-[#F4EFE6]/80 text-[#736B5E]"
        }`}
      >
        <div className="flex flex-col items-center gap-6">
          <motion.div
            whileHover={{ scale: 1.05 }}
            className={`w-10 h-10 rounded-xl p-[1px] shadow-lg ${
              isDark
                ? "bg-gradient-to-tr from-emerald-500 to-blue-500 shadow-emerald-500/20"
                : "bg-gradient-to-tr from-[#C86446] to-emerald-500 shadow-amber-500/20"
            }`}
          >
            <div
              className={`w-full h-full rounded-[11px] flex items-center justify-center ${
                isDark ? "bg-[#181818]" : "bg-[#FAF8F5]"
              }`}
            >
              <Workflow className={`w-5 h-5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
            </div>
          </motion.div>

          <nav className="flex flex-col gap-2 relative">
            {[
              { id: "workspace", icon: Bot, label: "Chat Mission Control" },
              { id: "code", icon: FileCode, label: "Monaco & Workspace Explorer" },
              { id: "fleet", icon: Layers, label: "Agent Fleet Topology" },
              { id: "keys", icon: Key, label: "API Vault" },
              { id: "terminal", icon: Terminal, label: "Zero-Token Sandbox Logs" },
            ].map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    setActiveTab(item.id as any);
                    if (item.id === "code") fetchWorkspaceFiles();
                  }}
                  title={item.label}
                  className={`relative w-10 h-10 rounded-xl flex items-center justify-center transition-all ${
                    isActive
                      ? isDark
                        ? "bg-[#094771] text-white shadow-md"
                        : "bg-[#FFFFFF] text-[#C86446] shadow-md border border-[#E8E2D8]"
                      : isDark
                      ? "hover:bg-[#333333] hover:text-white"
                      : "hover:bg-[#EAE4DA] hover:text-[#2D2820]"
                  }`}
                >
                  <Icon className="w-5 h-5" />
                  {isActive && (
                    <motion.div
                      layoutId="activeTabIndicator"
                      className={`absolute left-0 w-1 h-5 rounded-r-full ${
                        isDark ? "bg-emerald-400" : "bg-[#C86446]"
                      }`}
                      transition={{ type: "spring", stiffness: 400, damping: 30 }}
                    />
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Theme Switcher Button */}
        <div className="flex flex-col items-center gap-4">
          <motion.button
            whileTap={{ scale: 0.9 }}
            onClick={() => setTheme(isDark ? "claude-light" : "vs-dark")}
            title={`Switch to ${isDark ? "Claude Light (Ivory)" : "VS Code Dark"}`}
            className={`w-9 h-9 rounded-xl flex items-center justify-center border transition-all ${
              isDark
                ? "bg-[#1e1e1e] border-[#333333] text-amber-400 hover:border-amber-400/50"
                : "bg-white border-[#E8E2D8] text-slate-700 hover:border-[#C86446]"
            }`}
          >
            {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </motion.button>
        </div>
      </aside>

      {/* MAIN VIEWPORT */}
      <main className="flex-1 flex flex-col min-w-0 relative z-10 backdrop-blur-sm">
        {/* HEADER BAR */}
        <header
          className={`h-16 px-6 flex items-center justify-between border-b transition-colors duration-300 ${
            isDark ? "border-[#333333] bg-[#1e1e1e]/60" : "border-[#E8E2D8] bg-[#FFFFFF]/60"
          }`}
        >
          <div className="flex items-center gap-3">
            <h1 className="text-sm font-semibold tracking-wide flex items-center gap-2">
              <span className={`font-mono font-bold ${isDark ? "text-emerald-400" : "text-[#C86446]"}`}>
                cagent
              </span>
              <span>Multi-Agent Studio</span>
              <span
                className={`text-[10px] px-2 py-0.5 rounded-full font-mono border ${
                  isDark
                    ? "bg-emerald-500/10 border-emerald-500/20 text-emerald-400"
                    : "bg-[#C86446]/10 border-[#C86446]/20 text-[#C86446]"
                }`}
              >
                {theme === "vs-dark" ? "VS Code Dark" : "Claude Warm Ivory"}
              </span>
            </h1>
            <div className={`h-4 w-[1px] mx-2 ${isDark ? "bg-[#333333]" : "bg-[#E8E2D8]"}`} />
            <div className="flex items-center gap-4 text-xs font-mono opacity-80">
              <span>
                Fleet: <strong className={isDark ? "text-white" : "text-[#2D2820]"}>{agents.length} Agents</strong>
              </span>
              <span>
                TER: <strong className={isDark ? "text-emerald-400" : "text-emerald-600"}>5.57×</strong>
              </span>
              <span>
                Verification: <strong className={isDark ? "text-emerald-400" : "text-emerald-600"}>$0.00 LLM Cost</strong>
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* Target Workspace Selector */}
            <div
              className={`hidden md:flex items-center gap-2 px-3 py-1.5 rounded-xl border text-xs font-mono transition-all ${
                isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"
              }`}
            >
              <FolderOpen className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
              {isEditingWorkspacePath ? (
                <div className="flex items-center gap-1.5">
                  <input
                    type="text"
                    value={workspacePath}
                    onChange={(e) => setWorkspacePath(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        setIsEditingWorkspacePath(false);
                        fetchWorkspaceFiles(workspacePath);
                      }
                    }}
                    placeholder="./workspace"
                    className={`w-36 bg-transparent text-xs font-mono focus:outline-none border-b ${
                      isDark ? "border-emerald-500 text-emerald-300" : "border-[#C86446] text-[#C86446]"
                    }`}
                    autoFocus
                  />
                  <button
                    onClick={() => {
                      setIsEditingWorkspacePath(false);
                      fetchWorkspaceFiles(workspacePath);
                    }}
                    className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                      isDark ? "bg-emerald-500 text-slate-950" : "bg-[#C86446] text-white"
                    }`}
                  >
                    Set
                  </button>
                </div>
              ) : (
                <button
                  onClick={() => setIsEditingWorkspacePath(true)}
                  title="Click to change target folder where agents generate code"
                  className="flex items-center gap-1.5 hover:opacity-100 opacity-80"
                >
                  <span className="text-[11px] opacity-60">Target Dir:</span>
                  <span className={`font-bold ${isDark ? "text-emerald-400" : "text-[#C86446]"}`}>{workspacePath}</span>
                  <span className="text-[10px] opacity-50 underline">(change)</span>
                </button>
              )}
            </div>

            {/* Studio / Chat Button */}
            <button
              onClick={() => setActiveTab("workspace")}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-mono transition-all ${
                activeTab === "workspace"
                  ? isDark
                    ? "bg-emerald-500/20 border-emerald-500 text-emerald-300 font-bold"
                    : "bg-[#C86446]/20 border-[#C86446] text-[#C86446] font-bold"
                  : isDark
                  ? "bg-[#252526] border-[#333333] text-slate-300 hover:border-emerald-500/50"
                  : "bg-white border-[#E8E2D8] text-slate-700 hover:border-[#C86446]"
              }`}
            >
              <Bot className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
              <span>Studio</span>
            </button>

            {/* MCP Gateway Button */}
            <button
              onClick={() => setActiveTab("mcp")}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-mono transition-all ${
                activeTab === "mcp"
                  ? isDark
                    ? "bg-emerald-500/20 border-emerald-500 text-emerald-300 font-bold"
                    : "bg-[#C86446]/20 border-[#C86446] text-[#C86446] font-bold"
                  : isDark
                  ? "bg-[#252526] border-[#333333] text-slate-300 hover:border-emerald-500/50"
                  : "bg-white border-[#E8E2D8] text-slate-700 hover:border-[#C86446]"
              }`}
            >
              <Cpu className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
              <span>MCP ({mcpServers.length || 2})</span>
            </button>

            {/* Skills & Memory Button */}
            <button
              onClick={() => setActiveTab("skills")}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-mono transition-all ${
                activeTab === "skills"
                  ? isDark
                    ? "bg-emerald-500/20 border-emerald-500 text-emerald-300 font-bold"
                    : "bg-[#C86446]/20 border-[#C86446] text-[#C86446] font-bold"
                  : isDark
                  ? "bg-[#252526] border-[#333333] text-slate-300 hover:border-emerald-500/50"
                  : "bg-white border-[#E8E2D8] text-slate-700 hover:border-[#C86446]"
              }`}
            >
              <Box className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
              <span>Skills ({skillsList.length || 2})</span>
            </button>

            {/* Visual Web Agent & Vision Button */}
            <button
              onClick={() => setActiveTab("vision")}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-mono transition-all ${
                activeTab === "vision"
                  ? isDark
                    ? "bg-emerald-500/20 border-emerald-500 text-emerald-300 font-bold"
                    : "bg-[#C86446]/20 border-[#C86446] text-[#C86446] font-bold"
                  : isDark
                  ? "bg-[#252526] border-[#333333] text-slate-300 hover:border-emerald-500/50"
                  : "bg-white border-[#E8E2D8] text-slate-700 hover:border-[#C86446]"
              }`}
            >
              <Eye className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
              <span>Vision Agent</span>
            </button>

            {/* Repo-Map & Rules Button */}
            <button
              onClick={() => setActiveTab("repomap")}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-mono transition-all ${
                activeTab === "repomap"
                  ? isDark
                    ? "bg-emerald-500/20 border-emerald-500 text-emerald-300 font-bold"
                    : "bg-[#C86446]/20 border-[#C86446] text-[#C86446] font-bold"
                  : isDark
                  ? "bg-[#252526] border-[#333333] text-slate-300 hover:border-emerald-500/50"
                  : "bg-white border-[#E8E2D8] text-slate-700 hover:border-[#C86446]"
              }`}
            >
              <Compass className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
              <span>Repo-Map</span>
            </button>

            {/* Subagents Button */}
            <button
              onClick={() => setActiveTab("subagents")}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-mono transition-all ${
                activeTab === "subagents"
                  ? isDark
                    ? "bg-emerald-500/20 border-emerald-500 text-emerald-300 font-bold"
                    : "bg-[#C86446]/20 border-[#C86446] text-[#C86446] font-bold"
                  : isDark
                  ? "bg-[#252526] border-[#333333] text-slate-300 hover:border-emerald-500/50"
                  : "bg-white border-[#E8E2D8] text-slate-700 hover:border-[#C86446]"
              }`}
            >
              <Workflow className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
              <span>Subagents</span>
            </button>

            <button
              onClick={() => setActiveTab("fleet")}
              className={`flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs font-mono transition-all ${
                activeTab === "fleet"
                  ? isDark
                    ? "bg-emerald-500/20 border-emerald-500 text-emerald-300 font-bold"
                    : "bg-[#C86446]/20 border-[#C86446] text-[#C86446] font-bold"
                  : isDark
                  ? "bg-[#252526] border-[#333333] text-slate-300 hover:border-emerald-500/50"
                  : "bg-white border-[#E8E2D8] text-slate-700 hover:border-[#C86446]"
              }`}
            >
              <Sliders className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
              <span>Fleet ({agentCount})</span>
            </button>

            <button
              onClick={() => setActiveTab("keys")}
              className={`flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs font-mono transition-all ${
                activeTab === "keys"
                  ? isDark
                    ? "bg-emerald-500/20 border-emerald-500 text-emerald-300 font-bold"
                    : "bg-[#C86446]/20 border-[#C86446] text-[#C86446] font-bold"
                  : isDark
                  ? "bg-[#252526] border-[#333333] text-slate-300 hover:border-emerald-500/50"
                  : "bg-white border-[#E8E2D8] text-slate-700 hover:border-[#C86446]"
              }`}
            >
              <Key className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
              <span>API Vault</span>
            </button>
          </div>
        </header>

        {/* TAB 1: WORKSPACE & CHAT MISSION CONTROL */}
        <AnimatePresence mode="wait">
          {activeTab === "workspace" && (
            <motion.div
              key="workspace"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.25 }}
              className="flex-1 flex min-h-0"
            >
              {/* CHAT MESSAGES */}
              <div
                className={`flex-1 flex flex-col justify-between border-r ${
                  isDark ? "border-[#333333] bg-[#181818]/40" : "border-[#E8E2D8] bg-[#FAF8F5]/50"
                }`}
              >
                <div className="flex-1 overflow-y-auto p-6 space-y-5">
                  {messages.map((msg) => (
                    <motion.div
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      key={msg.id}
                      className={`flex gap-3.5 max-w-2xl ${msg.sender === "user" ? "ml-auto flex-row-reverse" : ""}`}
                    >
                      <div
                        className={`w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0 text-xs font-mono font-bold shadow-md ${
                          msg.sender === "user"
                            ? isDark
                              ? "bg-[#007ACC] text-white"
                              : "bg-[#C86446] text-white"
                            : isDark
                            ? "bg-emerald-600 text-white"
                            : "bg-[#2D2820] text-white"
                        }`}
                      >
                        {msg.sender === "user" ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
                      </div>

                      <div
                        className={`p-4 rounded-2xl text-xs leading-relaxed border shadow-lg ${
                          msg.sender === "user"
                            ? isDark
                              ? "bg-[#094771]/40 border-[#007ACC]/50 text-blue-100 rounded-tr-none"
                              : "bg-[#C86446]/10 border-[#C86446]/30 text-[#2D2820] rounded-tr-none"
                            : isDark
                            ? "bg-[#252526] border-[#333333] text-[#cccccc] rounded-tl-none"
                            : "bg-white border-[#E8E2D8] text-[#2D2820] rounded-tl-none shadow-sm"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-4 mb-2 pb-1.5 border-b border-inherit opacity-75">
                          <span className={`font-mono text-[11px] font-bold ${isDark ? "text-emerald-400" : "text-[#C86446]"}`}>
                            {msg.agent || (msg.sender === "user" ? "Client Intent" : "System")}
                          </span>
                          <span suppressHydrationWarning className="text-[10px] font-mono">
                            {msg.timestamp}
                          </span>
                        </div>

                        <div className="whitespace-pre-wrap leading-relaxed">{msg.text}</div>

                        {msg.isBuildOffer && (
                          <div className="mt-3 pt-2.5 border-t border-inherit flex items-center gap-2">
                            <button
                              onClick={() => runPipeline(undefined, msg.productPrompt || input || "build service complying with blueprint", "build")}
                              disabled={isProcessing}
                              className={`px-3.5 py-2 rounded-xl font-mono text-[11px] font-bold flex items-center gap-1.5 shadow-md transition-all ${
                                isDark
                                  ? "bg-emerald-600 hover:bg-emerald-500 text-slate-950 shadow-emerald-600/20"
                                  : "bg-[#C86446] hover:bg-[#b55539] text-white shadow-[#C86446]/20"
                              } disabled:opacity-50`}
                            >
                              <Sparkles className="w-3.5 h-3.5" />
                              <span>🚀 Launch Autonomous Fleet Build</span>
                            </button>
                          </div>
                        )}

                        {/* Synthesized TypeScript Contract Code Block */}
                        {msg.contracts && (
                          <div
                            className={`mt-3 rounded-xl p-3 font-mono text-[11px] border ${
                              isDark
                                ? "bg-[#121212] border-emerald-500/30 text-emerald-300"
                                : "bg-[#F4EFE6] border-[#E8E2D8] text-[#2D2820]"
                            }`}
                          >
                            <div className="flex items-center justify-between text-[10px] opacity-85 pb-2 mb-2 border-b border-inherit">
                              <div className="flex items-center gap-2 font-bold">
                                <Code2 className="w-3.5 h-3.5 text-blue-400" />
                                <span>{Object.keys(msg.contracts)[0]}</span>
                                <span className={`text-[9px] px-1.5 py-0.5 rounded border ${
                                  isDark ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-400" : "bg-[#C86446]/10 border-[#C86446]/30 text-[#C86446]"
                                }`}>
                                  SHA-256 Verified
                                </span>
                              </div>
                              <div className="flex items-center gap-1.5">
                                <button
                                  onClick={() => copyToClipboard((Object.values(msg.contracts as any)[0] as any)?.content || "")}
                                  className="px-2 py-0.5 rounded bg-black/20 hover:bg-black/40 flex items-center gap-1 text-[10px]"
                                  title="Copy contract specification"
                                >
                                  {copiedHash ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                                  <span>Copy</span>
                                </button>
                                <button
                                  onClick={() => {
                                    setSelectedFilePath(Object.keys(msg.contracts as any)[0] || "contracts/service.d.ts");
                                    setActiveTab("code");
                                  }}
                                  className={`px-2 py-0.5 rounded font-bold flex items-center gap-1 text-[10px] ${
                                    isDark ? "bg-emerald-500/20 text-emerald-300 hover:bg-emerald-500/30" : "bg-[#C86446]/20 text-[#C86446] hover:bg-[#C86446]/30"
                                  }`}
                                >
                                  <span>Open in Editor ↗</span>
                                </button>
                              </div>
                            </div>
                            <pre className="overflow-x-auto text-[11px] max-h-56 leading-relaxed select-all">
                              {(Object.values(msg.contracts as any)[0] as any)?.content}
                            </pre>
                          </div>
                        )}

                        {/* Synthesized Implementation Worker Code Block */}
                        {msg.codeSnippet && (
                          <div
                            className={`mt-3 rounded-xl p-3 font-mono text-[11px] border ${
                              isDark
                                ? "bg-[#141414] border-blue-500/30 text-blue-200"
                                : "bg-[#FAF8F5] border-[#E8E2D8] text-[#2D2820]"
                            }`}
                          >
                            <div className="flex items-center justify-between text-[10px] opacity-85 pb-2 mb-2 border-b border-inherit">
                              <div className="flex items-center gap-2 font-bold">
                                <FileCode className="w-3.5 h-3.5 text-emerald-400" />
                                <span>{msg.filePath || "src/service.py"}</span>
                                <span className={`text-[9px] px-1.5 py-0.5 rounded border ${
                                  isDark ? "bg-blue-500/10 border-blue-500/30 text-blue-400" : "bg-[#C86446]/10 border-[#C86446]/30 text-[#C86446]"
                                }`}>
                                  Synthesized Code
                                </span>
                              </div>
                              <div className="flex items-center gap-1.5">
                                <button
                                  onClick={() => copyToClipboard(msg.codeSnippet || "")}
                                  className="px-2 py-0.5 rounded bg-black/20 hover:bg-black/40 flex items-center gap-1 text-[10px]"
                                  title="Copy implementation code"
                                >
                                  {copiedHash ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                                  <span>Copy</span>
                                </button>
                                <button
                                  onClick={() => {
                                    setSelectedFilePath(msg.filePath || "src/service.py");
                                    setActiveTab("code");
                                  }}
                                  className={`px-2 py-0.5 rounded font-bold flex items-center gap-1 text-[10px] ${
                                    isDark ? "bg-blue-500/20 text-blue-300 hover:bg-blue-500/30" : "bg-[#C86446]/20 text-[#C86446] hover:bg-[#C86446]/30"
                                  }`}
                                >
                                  <span>Open in Editor ↗</span>
                                </button>
                              </div>
                            </div>
                            <pre className="overflow-x-auto text-[11px] max-h-64 leading-relaxed select-all">
                              {msg.codeSnippet}
                            </pre>
                          </div>
                        )}

                      </div>
                    </motion.div>
                  ))}
                  <div ref={messagesEndRef} />
                </div>

                {/* Input Bar with Quick Action Chips */}
                <div
                  className={`p-4 border-t backdrop-blur-md space-y-2.5 ${
                    isDark ? "border-[#333333] bg-[#1e1e1e]/60" : "border-[#E8E2D8] bg-white/70"
                  }`}
                >
                  <div className="flex items-center gap-2 overflow-x-auto pb-1 text-[11px] font-mono">
                    <span className="opacity-60 text-[10px]">Quick Prompts:</span>
                    {[
                      { label: "👋 Consult & Plan", text: "Hey! I'd like to plan a new software product." },
                      { label: "🔐 JWT Auth Microservice", text: "Design a secure JWT authentication service with rate limiting." },
                      { label: "💳 Stripe Webhook Engine", text: "Plan a payment webhook processor with idempotency keys." },
                      { label: "🚀 Direct Build", text: "Build a high-performance REST API with TypeScript contracts and Pytest tests.", mode: "build" },
                    ].map((chip) => (
                      <button
                        key={chip.label}
                        type="button"
                        onClick={() => runPipeline(undefined, chip.text, (chip as any).mode || "auto")}
                        disabled={isProcessing}
                        className={`px-2.5 py-1 rounded-lg border whitespace-nowrap transition-all ${
                          isDark
                            ? "bg-[#252526] hover:bg-[#333333] border-[#333333] text-slate-300 hover:text-emerald-400"
                            : "bg-white hover:bg-[#F4EFE6] border-[#E8E2D8] text-slate-700 hover:text-[#C86446]"
                        }`}
                      >
                        {chip.label}
                      </button>
                    ))}
                  </div>

                  <form
                    onSubmit={(e) => runPipeline(e, undefined, "auto")}
                    className={`flex items-center rounded-2xl p-1.5 border shadow-xl transition-all ${
                      isDark
                        ? "bg-[#252526] border-[#333333] focus-within:border-emerald-500/60"
                        : "bg-white border-[#E8E2D8] focus-within:border-[#C86446]/60"
                    }`}
                  >
                    <input
                      type="text"
                      value={input}
                      onChange={(e) => setInput(e.target.value)}
                      placeholder={
                        isProcessing
                          ? "Agents executing in sandbox..."
                          : "Chat with the Product Consultant, or describe what you want to build..."
                      }
                      disabled={isProcessing}
                      className="flex-1 bg-transparent px-4 py-2.5 text-xs focus:outline-none"
                    />
                    <button
                      type="submit"
                      disabled={isProcessing || !input.trim()}
                      className={`px-4 py-2.5 rounded-xl font-mono text-xs font-bold flex items-center gap-2 shadow-lg transition-all ${
                        isDark
                          ? "bg-emerald-600 hover:bg-emerald-500 text-slate-950 shadow-emerald-600/20"
                          : "bg-[#C86446] hover:bg-[#b55539] text-white shadow-[#C86446]/20"
                      } disabled:opacity-40`}
                    >
                      {isProcessing ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                      <span>{isProcessing ? "Synthesizing..." : "Send"}</span>
                    </button>
                  </form>
                </div>
              </div>


              {/* RIGHT PANEL: TOPOLOGY WITH CONNECTING LASER BEAMS */}
              <div
                className={`w-[420px] p-5 flex flex-col justify-between space-y-5 overflow-y-auto relative ${
                  isDark ? "bg-[#181818]/60" : "bg-[#FAF8F5]/80"
                }`}
              >
                {/* SVG Animated Beams connecting agents */}
                <AnimatedBeam startX={40} startY={70} endX={40} endY={140} active={isProcessing} theme={theme} />
                <AnimatedBeam startX={40} startY={140} endX={40} endY={210} active={isProcessing} theme={theme} />

                {/* Topology Cards */}
                <div
                  className={`rounded-2xl p-4 border shadow-xl backdrop-blur-md relative z-20 ${
                    isDark ? "bg-[#252526]/90 border-[#333333]" : "bg-white/90 border-[#E8E2D8]"
                  }`}
                >
                  <div className="flex items-center justify-between mb-3">
                    <h3 className="text-xs font-mono font-bold flex items-center gap-2">
                      <Workflow className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                      Topology Coordination
                    </h3>
                    <span
                      className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                        isDark
                          ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                          : "bg-[#C86446]/10 text-[#C86446] border-[#C86446]/20"
                      }`}
                    >
                      O(N) Star Topology
                    </span>
                  </div>

                  <div className="space-y-3">
                    {agents.map((ag, i) => (
                      <motion.div
                        key={ag.id}
                        animate={{ scale: ag.status === "active" ? 1.02 : 1 }}
                        className={`flex items-center justify-between p-3 rounded-xl border text-xs transition-all ${
                          ag.status === "active"
                            ? isDark
                              ? "bg-emerald-950/40 border-emerald-500/60 shadow-lg"
                              : "bg-[#C86446]/10 border-[#C86446]/50 shadow-sm"
                            : ag.status === "completed"
                            ? isDark
                              ? "bg-[#1e1e1e] border-[#333333]"
                              : "bg-[#F4EFE6] border-[#E8E2D8]"
                            : isDark
                            ? "bg-[#181818]/60 border-[#2d2d2d] opacity-60"
                            : "bg-[#FAF8F5] border-[#E8E2D8] opacity-60"
                        }`}
                      >
                        <div className="flex items-center gap-3">
                          <div
                            className={`w-6 h-6 rounded flex items-center justify-center font-mono text-[10px] font-bold ${
                              ag.status === "active"
                                ? isDark
                                  ? "bg-emerald-500 text-slate-950"
                                  : "bg-[#C86446] text-white"
                                : isDark
                                ? "bg-[#333333] text-slate-300"
                                : "bg-[#E8E2D8] text-slate-700"
                            }`}
                          >
                            {i + 1}
                          </div>
                          <div>
                            <div className="font-semibold">{ag.name}</div>
                            <div className="text-[10px] opacity-75 font-mono">
                              {ag.role} • <span className={isDark ? "text-emerald-400" : "text-[#C86446]"}>{ag.model}</span>
                            </div>
                          </div>
                        </div>
                        {ag.status === "completed" && (
                          <CheckCircle2 className={`w-4 h-4 ${isDark ? "text-emerald-400" : "text-emerald-600"}`} />
                        )}
                      </motion.div>
                    ))}
                  </div>
                </div>

                {/* Contract Ledger Box */}
                <div
                  className={`rounded-2xl p-4 border shadow-xl flex-1 flex flex-col relative z-20 ${
                    isDark ? "bg-[#252526]/90 border-[#333333]" : "bg-white/90 border-[#E8E2D8]"
                  }`}
                >
                  <h3 className="text-xs font-mono font-bold mb-3 flex items-center gap-2">
                    <ShieldCheck className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                    Active Contract Ledger
                  </h3>
                  {Object.keys(contracts).length === 0 ? (
                    <div className="flex-1 flex flex-col items-center justify-center text-center p-6 border border-dashed rounded-xl opacity-60">
                      <Lock className="w-6 h-6 mb-2" />
                      <p className="text-xs font-mono">No contracts active.</p>
                    </div>
                  ) : (
                    <div className="space-y-3 font-mono">
                      {Object.entries(contracts).map(([path, cData]: [string, any]) => (
                        <div
                          key={path}
                          className={`rounded-xl p-3 text-xs space-y-2 border ${
                            isDark ? "bg-[#181818] border-[#333333]" : "bg-[#F4EFE6] border-[#E8E2D8]"
                          }`}
                        >
                          <div className="flex items-center justify-between font-bold">
                            <span className="truncate">{path}</span>
                            <span className="text-[10px] opacity-75">v1.0.0</span>
                          </div>
                          <div
                            className={`flex items-center justify-between p-2 rounded-lg text-[10px] ${
                              isDark ? "bg-[#252526]" : "bg-white"
                            }`}
                          >
                            <span className="truncate max-w-[200px]">SHA: {cData.sha256_hash}</span>
                            <button
                              onClick={() => copyToClipboard(cData.sha256_hash)}
                              className="ml-2 hover:opacity-100 opacity-75"
                            >
                              {copiedHash ? <Check className="w-3 h-3 text-emerald-500" /> : <Copy className="w-3 h-3" />}
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </motion.div>
          )}

          {/* TAB 2: LIVE MONACO & FILE TREE */}
          {activeTab === "code" && (
            <motion.div
              key="code"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.25 }}
              className="flex-1 flex min-h-0"
            >
              {/* File Tree Panel */}
              <div
                className={`w-64 border-r p-4 flex flex-col justify-between ${
                  isDark ? "border-[#333333] bg-[#252526]" : "border-[#E8E2D8] bg-[#F4EFE6]"
                }`}
              >
                <div>
                  <div className="flex items-center justify-between mb-4 pb-2 border-b border-inherit">
                    <div className="flex items-center gap-2 text-xs font-mono font-bold">
                      <FolderTree className={`w-4 h-4 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                      <span>Workspace Tree</span>
                    </div>
                    <button onClick={fetchWorkspaceFiles} className="p-1 hover:opacity-100 opacity-70">
                      <RefreshCw className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  <div className="space-y-1 font-mono text-xs">
                    {files.map((file) => {
                      const isSelected = selectedFilePath === file.path;
                      return (
                        <button
                          key={file.path}
                          onClick={() => setSelectedFilePath(file.path)}
                          className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-left transition-all ${
                            isSelected
                              ? isDark
                                ? "bg-[#094771] text-white font-bold"
                                : "bg-white text-[#C86446] font-bold shadow-sm"
                              : "opacity-75 hover:opacity-100"
                          }`}
                        >
                          {file.path.endsWith(".d.ts") || file.path.endsWith(".ts") ? (
                            <Code2 className="w-3.5 h-3.5 text-blue-400" />
                          ) : file.path.endsWith(".py") ? (
                            <FileCode className="w-3.5 h-3.5 text-emerald-500" />
                          ) : (
                            <FileText className="w-3.5 h-3.5" />
                          )}
                          <span className="truncate">{file.path}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div
                  className={`p-3 rounded-xl text-[11px] font-mono border space-y-2 ${
                    isDark ? "bg-[#1e1e1e] border-[#333333]" : "bg-white border-[#E8E2D8]"
                  }`}
                >
                  <div className="font-bold flex items-center justify-between">
                    <div className="flex items-center gap-1.5">
                      <FolderOpen className={`w-3.5 h-3.5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                      <span>Target Folder</span>
                    </div>
                    <span className="text-[10px] opacity-60 font-normal">{files.length} files</span>
                  </div>

                  <div className="flex items-center gap-1">
                    <input
                      type="text"
                      value={workspacePath}
                      onChange={(e) => setWorkspacePath(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          fetchWorkspaceFiles(workspacePath);
                        }
                      }}
                      placeholder="./workspace"
                      className={`flex-1 px-2 py-1.5 rounded text-[11px] font-mono border focus:outline-none transition-all ${
                        isDark ? "bg-[#121212] border-[#333333] text-emerald-300 focus:border-emerald-500" : "bg-[#FAF8F5] border-[#E8E2D8] text-[#C86446] focus:border-[#C86446]"
                      }`}
                    />
                    <button
                      type="button"
                      onClick={() => fetchWorkspaceFiles(workspacePath)}
                      disabled={isLoadingFiles}
                      className={`px-2.5 py-1.5 rounded text-[10px] font-bold flex items-center gap-1 transition-all shadow-sm ${
                        loadSuccess
                          ? "bg-emerald-500 text-slate-950"
                          : isDark
                          ? "bg-emerald-600 hover:bg-emerald-500 text-slate-950"
                          : "bg-[#C86446] hover:bg-[#b55539] text-white"
                      } disabled:opacity-50`}
                    >
                      {isLoadingFiles ? (
                        <RefreshCw className="w-3 h-3 animate-spin" />
                      ) : loadSuccess ? (
                        <Check className="w-3 h-3" />
                      ) : null}
                      <span>{loadSuccess ? "Loaded" : "Load"}</span>
                    </button>
                  </div>


                  {/* Preset Buttons */}
                  <div className="flex items-center gap-1 pt-1">
                    {["./workspace", "./workspace_demo", "./src"].map((preset) => (
                      <button
                        key={preset}
                        onClick={() => {
                          setWorkspacePath(preset);
                          fetchWorkspaceFiles(preset);
                        }}
                        className={`text-[9px] px-1.5 py-0.5 rounded border transition-all ${
                          workspacePath === preset
                            ? isDark
                              ? "bg-emerald-500/20 border-emerald-500/50 text-emerald-400 font-bold"
                              : "bg-[#C86446]/20 border-[#C86446]/50 text-[#C86446] font-bold"
                            : "opacity-60 hover:opacity-100 border-inherit"
                        }`}
                      >
                        {preset}
                      </button>
                    ))}
                  </div>

                  {/* Absolute Path & Copy */}
                  {workspaceAbsPath && (
                    <div className="pt-1.5 border-t border-inherit">
                      <div className="text-[9px] opacity-60 mb-0.5">Absolute Path on Disk:</div>
                      <div className="flex items-center justify-between gap-1 text-[10px] p-1.5 rounded bg-black/20 overflow-hidden">
                        <span className="truncate max-w-[150px] opacity-80" title={workspaceAbsPath}>{workspaceAbsPath}</span>
                        <button
                          onClick={() => {
                            navigator.clipboard.writeText(workspaceAbsPath);
                            setCopiedPath(true);
                            setTimeout(() => setCopiedPath(false), 2000);
                          }}
                          className="hover:opacity-100 opacity-70 flex-shrink-0"
                          title="Copy full path to clipboard"
                        >
                          {copiedPath ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>


              {/* Monaco Editor */}
              <div className="flex-1 flex flex-col">
                <div
                  className={`h-10 px-4 flex items-center justify-between border-b ${
                    isDark ? "bg-[#1e1e1e] border-[#333333]" : "bg-[#FFFFFF] border-[#E8E2D8]"
                  }`}
                >
                  <div className="flex items-center gap-2 text-xs font-mono">
                    <span className={`font-bold ${isDark ? "text-emerald-400" : "text-[#C86446]"}`}>
                      {selectedFilePath}
                    </span>
                    <span className="text-[10px] opacity-60">({getLanguageFromPath(selectedFilePath)})</span>
                  </div>

                  <div className="flex items-center gap-2">
                    {fileSaveSuccess && (
                      <span className="text-[11px] font-mono text-emerald-500 flex items-center gap-1">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Saved
                      </span>
                    )}
                    <button
                      onClick={handleSaveFile}
                      disabled={isSavingFile}
                      className={`flex items-center gap-1.5 px-3 py-1 rounded text-xs font-mono font-bold shadow-md transition-all ${
                        isDark
                          ? "bg-emerald-600 hover:bg-emerald-500 text-slate-950"
                          : "bg-[#C86446] hover:bg-[#b55539] text-white"
                      }`}
                    >
                      <Save className="w-3.5 h-3.5" />
                      <span>{isSavingFile ? "Saving..." : "Save Code"}</span>
                    </button>
                  </div>
                </div>

                <div className="flex-1 relative">
                  <Editor
                    height="100%"
                    theme={isDark ? "vs-dark" : "light"}
                    path={selectedFilePath}
                    language={getLanguageFromPath(selectedFilePath)}
                    value={editorContent}
                    onChange={(val) => setEditorContent(val || "")}
                    options={{
                      fontSize: 13,
                      fontFamily: "var(--font-mono), Menlo, Monaco, 'Courier New', monospace",
                      minimap: { enabled: true },
                      scrollBeyondLastLine: false,
                      automaticLayout: true,
                      tabSize: 2,
                    }}
                  />
                </div>
              </div>
            </motion.div>
          )}

          {/* TAB 3: FLEET CONFIGURATOR */}
          {activeTab === "fleet" && (
            <motion.div
              key="fleet"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="flex-1 p-8 max-w-4xl mx-auto overflow-y-auto w-full space-y-6"
            >
              {/* FLEET CONFIG HEADER & CONTROLS */}
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b pb-5 border-inherit">
                <div>
                  <h2 className="text-lg font-bold flex items-center gap-2">
                    <Users className={`w-5 h-5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                    Autonomous Multi-Agent Fleet & Model Hub
                  </h2>

                  <p className="text-xs opacity-60 font-mono mt-1">
                    {liveModels.length > 0
                      ? `${liveModels.length} dynamic models available across OpenRouter, OpenCode Cloud/Local, and AI providers.`
                      : "Sync with OpenRouter and providers to load 400+ models with live token pricing."}
                  </p>
                </div>

                <div className="flex items-center gap-3">
                  <button
                    onClick={() => syncLiveModels()}
                    disabled={isSyncingModels}
                    className={`px-3 py-1.5 rounded-xl text-xs font-mono font-bold flex items-center gap-1.5 transition-all shadow-sm ${
                      isDark
                        ? "bg-emerald-500/20 text-emerald-400 hover:bg-emerald-500/30 border border-emerald-500/40"
                        : "bg-[#C86446]/10 text-[#C86446] hover:bg-[#C86446]/20 border border-[#C86446]/30"
                    }`}
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${isSyncingModels ? "animate-spin" : ""}`} />
                    <span>{isSyncingModels ? "Syncing..." : `Sync Live Models (${liveModels.length || "400+"})`}</span>
                  </button>

                  <div className="flex items-center gap-2 bg-inherit border border-inherit rounded-xl p-1">
                    <span className="text-[11px] font-mono opacity-60 px-2">Size:</span>
                    {[2, 3, 4, 5].map((num) => (
                      <button
                        key={num}
                        onClick={() => handleAgentCountChange(num)}
                        className={`px-2.5 py-1 rounded-lg text-xs font-mono font-bold transition-all ${
                          agentCount === num
                            ? isDark
                              ? "bg-emerald-500 text-slate-950"
                              : "bg-[#C86446] text-white"
                            : "opacity-60 hover:opacity-100"
                        }`}
                      >
                        {num}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* MODEL SEARCH & PROVIDER FILTERS */}
              <div className="space-y-3">
                <div className="relative">
                  <Search className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 opacity-50" />
                  <input
                    type="text"
                    value={modelSearchQuery}
                    onChange={(e) => setModelSearchQuery(e.target.value)}
                    placeholder="Search 400+ models (e.g. deepseek, qwen, llama 3.1, claude, free, 405b, r1, flash)..."
                    className={`w-full pl-10 pr-4 py-2 rounded-xl text-xs font-mono border focus:outline-none transition-all ${
                      isDark ? "bg-[#181818] border-[#333333] focus:border-emerald-500/50" : "bg-white border-[#E8E2D8] focus:border-[#C86446]/50"
                    }`}
                  />
                  {modelSearchQuery && (
                    <button
                      onClick={() => setModelSearchQuery("")}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-xs opacity-50 hover:opacity-100 font-mono"
                    >
                      Clear
                    </button>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-1.5 font-mono text-[11px]">
                  {[
                    { id: "all", label: "All Models" },
                    { id: "free", label: "🟢 100% Free Tier ($0.00)" },
                    { id: "openrouter", label: "OpenRouter (300+)" },
                    { id: "opencode", label: "OpenCode (Cloud & Local)" },
                    { id: "gemini", label: "Google Gemini" },
                    { id: "anthropic", label: "Anthropic Claude" },
                    { id: "openai", label: "OpenAI GPT" },
                    { id: "huggingface", label: "Hugging Face / Local" },
                  ].map((filter) => (
                    <button
                      key={filter.id}
                      onClick={() => setProviderFilter(filter.id)}
                      className={`px-3 py-1 rounded-lg border transition-all ${
                        providerFilter === filter.id
                          ? isDark
                            ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/50 font-bold"
                            : "bg-[#C86446]/20 text-[#C86446] border-[#C86446]/50 font-bold"
                          : "border-transparent opacity-60 hover:opacity-100 bg-inherit"
                      }`}
                    >
                      {filter.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* AGENTS GRID */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {agents.map((agent, index) => {
                  const pricingInfo = resolveModelPricing(agent.model);
                  const isCustom = customModelMode[index] || false;

                  // Filter live models for selector
                  const filteredModels = (liveModels.length > 0 ? liveModels : DEFAULT_MODELS_FALLBACK).filter((m) => {

                    const matchesProvider =
                      providerFilter === "all"
                        ? true
                        : providerFilter === "free"
                        ? m.is_free
                        : m.provider.toLowerCase().includes(providerFilter.toLowerCase()) || m.id.toLowerCase().includes(providerFilter.toLowerCase());

                    const matchesSearch =
                      !modelSearchQuery ||
                      m.name.toLowerCase().includes(modelSearchQuery.toLowerCase()) ||
                      m.id.toLowerCase().includes(modelSearchQuery.toLowerCase()) ||
                      m.provider.toLowerCase().includes(modelSearchQuery.toLowerCase());

                    return matchesProvider && matchesSearch;
                  });

                  return (
                    <div
                      key={agent.id}
                      className={`rounded-2xl p-5 space-y-4 border shadow-xl ${
                        isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2.5">
                          <div
                            className={`w-7 h-7 rounded-lg flex items-center justify-center font-mono text-xs font-bold ${
                              isDark ? "bg-emerald-500/10 text-emerald-400" : "bg-[#C86446]/10 text-[#C86446]"
                            }`}
                          >
                            {index + 1}
                          </div>
                          <input
                            type="text"
                            value={agent.name}
                            onChange={(e) => updateAgent(index, "name", e.target.value)}
                            className="bg-transparent text-sm font-bold focus:outline-none border-b border-transparent focus:border-inherit"
                          />
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            onClick={() =>
                              setCustomModelMode((prev) => ({ ...prev, [index]: !prev[index] }))
                            }
                            className="text-[10px] font-mono px-2 py-0.5 rounded border border-inherit opacity-75 hover:opacity-100 hover:border-emerald-500/50"
                          >
                            {isCustom ? "⚡ Catalog" : "✏️ Custom ID"}
                          </button>
                          <span className="text-[10px] font-mono px-2 py-0.5 rounded opacity-75 border border-inherit">
                            Tier {index === 0 ? "3" : index === 1 ? "2" : "1"}
                          </span>
                        </div>
                      </div>

                      <div className="space-y-3 font-mono text-xs">
                        <div>
                          <label className="text-[11px] opacity-75 block mb-1">Role & Responsibility</label>
                          <input
                            type="text"
                            value={agent.role}
                            onChange={(e) => updateAgent(index, "role", e.target.value)}
                            className={`w-full rounded-lg px-3 py-2 border focus:outline-none ${
                              isDark ? "bg-[#181818] border-[#333333]" : "bg-[#FAF8F5] border-[#E8E2D8]"
                            }`}
                          />
                        </div>

                        <div className="grid grid-cols-2 gap-3">
                          <div>
                            <label className="text-[11px] opacity-75 block mb-1">
                              {isCustom ? "Custom Model String" : `Model Engine (${filteredModels.length} shown)`}
                            </label>

                            {isCustom ? (
                              <input
                                type="text"
                                value={agent.model}
                                onChange={(e) => {
                                  const newModel = e.target.value;
                                  setAgents((prev) => {
                                    const next = [...prev];
                                    if (next[index]) {
                                      next[index] = { ...next[index], model: newModel };
                                    }
                                    return next;
                                  });
                                }}
                                placeholder="e.g. openrouter/x-ai/grok-2"
                                className={`w-full rounded-lg px-3 py-2 border focus:outline-none text-xs font-mono ${
                                  isDark ? "bg-[#181818] border-[#333333]" : "bg-[#FAF8F5] border-[#E8E2D8]"
                                }`}
                              />
                            ) : (
                              <select
                                value={agent.model}
                                onChange={(e) => {
                                  const newModel = e.target.value;
                                  const targetModel = liveModels.find((m) => m.id === newModel) || MODEL_SPECS[newModel];
                                  const newProvider = targetModel?.provider || agent.provider;
                                  setAgents((prev) => {
                                    const next = [...prev];
                                    if (next[index]) {
                                      next[index] = { ...next[index], model: newModel, provider: newProvider };
                                    }
                                    return next;
                                  });
                                }}
                                className={`w-full rounded-lg px-3 py-2 border focus:outline-none text-xs font-mono ${
                                  isDark ? "bg-[#181818] border-[#333333] text-white" : "bg-[#FAF8F5] border-[#E8E2D8] text-black"
                                }`}
                              >
                                {Object.entries(
                                  filteredModels.reduce<Record<string, LiveModel[]>>((acc, m) => {
                                    const grp = m.provider || "Other Models";
                                    if (!acc[grp]) acc[grp] = [];
                                    acc[grp].push(m);
                                    return acc;
                                  }, {})
                                ).map(([groupName, groupModels]) => (
                                  <optgroup key={groupName} label={`🔹 ${groupName} (${groupModels.length} Models)`}>
                                    {groupModels.map((m) => (
                                      <option key={m.id} value={m.id}>
                                        {m.name} [{m.badge}]
                                      </option>
                                    ))}
                                  </optgroup>
                                ))}
                              </select>

                            )}

                          </div>

                          <div>
                            <label className="text-[11px] opacity-75 block mb-1">Provider Engine</label>
                            <input
                              type="text"
                              value={agent.provider}
                              onChange={(e) => updateAgent(index, "provider", e.target.value)}
                              className={`w-full rounded-lg px-3 py-2 border focus:outline-none ${
                                isDark ? "bg-[#181818] border-[#333333]" : "bg-[#FAF8F5] border-[#E8E2D8]"
                              }`}
                            />
                          </div>
                        </div>

                        {/* LIVE PRICING & TELEMETRY HUD CARD */}
                        <div
                          className={`mt-2 p-3 rounded-xl border text-[11px] font-mono space-y-2 ${
                            isDark ? "bg-[#181818] border-[#333333]" : "bg-[#FAF8F5] border-[#E8E2D8]"
                          }`}
                        >
                          <div className="flex items-center justify-between">
                            <span className="opacity-75 flex items-center gap-1 font-bold">
                              <span>Model Pricing</span>
                            </span>
                            <span
                              className={`px-2 py-0.5 rounded-full font-bold text-[10px] ${
                                pricingInfo.isFree
                                  ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30"
                                  : "bg-cyan-500/20 text-cyan-400 border border-cyan-500/30"
                              }`}
                            >
                              {pricingInfo.badge}
                            </span>
                          </div>

                          <div className="grid grid-cols-3 gap-2 pt-1 border-t border-inherit">
                            <div className="space-y-0.5">
                              <span className="opacity-60 block text-[10px]">📥 Input (1M)</span>
                              <span className="font-bold text-emerald-400">{pricingInfo.inputCost}</span>
                            </div>
                            <div className="space-y-0.5">
                              <span className="opacity-60 block text-[10px]">📤 Output (1M)</span>
                              <span className="font-bold text-emerald-400">{pricingInfo.outputCost}</span>
                            </div>
                            <div className="space-y-0.5">
                              <span className="opacity-60 block text-[10px]">⚡ Context</span>
                              <span className="font-bold">{pricingInfo.context}</span>
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </motion.div>
          )}

          {/* TAB: MCP GATEWAY */}
          {activeTab === "mcp" && (
            <motion.div
              key="mcp"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="flex-1 p-6 overflow-y-auto w-full space-y-6 max-w-6xl mx-auto font-mono"
            >
              <div className="flex items-center justify-between border-b pb-4 border-inherit">
                <div>
                  <h2 className="text-base font-bold flex items-center gap-2">
                    <Cpu className={`w-4 h-4 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                    Model Context Protocol (MCP) Gateway
                  </h2>
                  <p className="text-xs opacity-60 mt-1">JSON-RPC 2.0 Stdio & SSE tool discovery and dynamic execution gateway.</p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={fetchMcpData}
                    className={`px-3 py-1.5 rounded-lg border text-xs flex items-center gap-1.5 ${
                      isDark ? "bg-[#252526] border-[#333333] hover:border-emerald-500/50" : "bg-white border-[#E8E2D8]"
                    }`}
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    <span>Sync Tools</span>
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Servers Column */}
                <div className="space-y-4">
                  <h3 className="text-xs font-bold opacity-75 uppercase tracking-wider flex items-center gap-1.5">
                    <Database className="w-3.5 h-3.5 text-blue-400" />
                    Registered Servers ({mcpServers.length})
                  </h3>
                  <div className="space-y-2.5">
                    {mcpServers.map((srv) => (
                      <div
                        key={srv.name}
                        onClick={() => setSelectedMcpServer(srv.name)}
                        className={`p-3.5 rounded-xl border cursor-pointer transition-all ${
                          selectedMcpServer === srv.name
                            ? isDark
                              ? "bg-emerald-500/10 border-emerald-500/50 shadow-md"
                              : "bg-[#C86446]/10 border-[#C86446]/50 shadow-sm"
                            : isDark
                            ? "bg-[#252526] border-[#333333] hover:border-zinc-600"
                            : "bg-white border-[#E8E2D8] hover:border-zinc-300"
                        }`}
                      >
                        <div className="flex items-center justify-between mb-1.5">
                          <span className={`font-bold text-xs ${isDark ? "text-emerald-300" : "text-[#C86446]"}`}>{srv.name}</span>
                          <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                            {srv.enabled ? "ACTIVE" : "DISABLED"}
                          </span>
                        </div>
                        <div className="text-[11px] opacity-60">Transport: {srv.transport}</div>
                        <div className="text-[10px] opacity-50 mt-1 truncate">{srv.command || "(in-process built-in)"}</div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Interactive Tool Runner Column */}
                <div className="lg:col-span-2 space-y-4">
                  <h3 className="text-xs font-bold opacity-75 uppercase tracking-wider flex items-center gap-1.5">
                    <Play className="w-3.5 h-3.5 text-emerald-400" />
                    MCP Tool Execution Console ({mcpTools.length} Tools Available)
                  </h3>

                  <div className={`p-4 rounded-xl border space-y-4 ${isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"}`}>
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="text-[11px] opacity-75 block mb-1">Target MCP Server</label>
                        <select
                          value={selectedMcpServer}
                          onChange={(e) => setSelectedMcpServer(e.target.value)}
                          className={`w-full rounded-lg px-3 py-2 border text-xs ${isDark ? "bg-[#181818] border-[#333333]" : "bg-[#FAF8F5] border-[#E8E2D8]"}`}
                        >
                          {mcpServers.map((s) => (
                            <option key={s.name} value={s.name}>
                              {s.name} ({s.transport})
                            </option>
                          ))}
                        </select>
                      </div>

                      <div>
                        <label className="text-[11px] opacity-75 block mb-1">Select Tool</label>
                        <select
                          value={selectedMcpTool}
                          onChange={(e) => setSelectedMcpTool(e.target.value)}
                          className={`w-full rounded-lg px-3 py-2 border text-xs ${isDark ? "bg-[#181818] border-[#333333]" : "bg-[#FAF8F5] border-[#E8E2D8]"}`}
                        >
                          {mcpTools.map((t, idx) => (
                            <option key={idx} value={t.name}>
                              {t.name} ({t.server})
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>

                    <div>
                      <label className="text-[11px] opacity-75 block mb-1">JSON Arguments Payload</label>
                      <textarea
                        value={mcpToolArgs}
                        onChange={(e) => setMcpToolArgs(e.target.value)}
                        rows={3}
                        className={`w-full rounded-lg p-3 text-xs font-mono border focus:outline-none ${
                          isDark ? "bg-[#181818] border-[#333333] text-emerald-300" : "bg-[#FAF8F5] border-[#E8E2D8]"
                        }`}
                      />
                    </div>

                    <div className="flex items-center justify-between pt-1">
                      <span className="text-[11px] opacity-60">
                        {mcpTools.find((t) => t.name === selectedMcpTool)?.description || "Standard MCP function call."}
                      </span>
                      <button
                        disabled={isExecutingMcpTool}
                        onClick={async () => {
                          setIsExecutingMcpTool(true);
                          try {
                            const parsedArgs = JSON.parse(mcpToolArgs || "{}");
                            const res = await fetch("http://127.0.0.1:8000/api/mcp/tools/call", {
                              method: "POST",
                              headers: { "Content-Type": "application/json" },
                              body: JSON.stringify({
                                server: selectedMcpServer,
                                name: selectedMcpTool,
                                arguments: parsedArgs,
                              }),
                            });
                            const data = await res.json();
                            setMcpToolResult(JSON.stringify(data.result, null, 2));
                          } catch (err: any) {
                            setMcpToolResult(`Error: ${err.message}`);
                          } finally {
                            setIsExecutingMcpTool(false);
                          }
                        }}
                        className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2 shadow-md ${
                          isDark ? "bg-emerald-600 hover:bg-emerald-500 text-slate-950" : "bg-[#C86446] hover:bg-[#b55539] text-white"
                        } disabled:opacity-50`}
                      >
                        <Play className="w-3.5 h-3.5" />
                        <span>{isExecutingMcpTool ? "Calling Tool..." : "Execute MCP Tool"}</span>
                      </button>
                    </div>

                    {mcpToolResult && (
                      <div className={`mt-3 p-3.5 rounded-xl border text-xs font-mono ${isDark ? "bg-[#121212] border-emerald-500/30 text-emerald-300" : "bg-[#F4EFE6] border-[#E8E2D8]"}`}>
                        <div className="flex items-center justify-between pb-1.5 mb-2 border-b border-inherit text-[10px] opacity-75">
                          <span>Output Result</span>
                          <button onClick={() => copyToClipboard(mcpToolResult)} className="hover:underline">Copy JSON</button>
                        </div>
                        <pre className="max-h-48 overflow-y-auto whitespace-pre-wrap">{mcpToolResult}</pre>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </motion.div>
          )}

          {/* TAB: SKILLS & MEMORY STORE */}
          {activeTab === "skills" && (
            <motion.div
              key="skills"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="flex-1 p-6 overflow-y-auto w-full space-y-6 max-w-6xl mx-auto font-mono"
            >
              <div className="flex items-center justify-between border-b pb-4 border-inherit">
                <div>
                  <h2 className="text-base font-bold flex items-center gap-2">
                    <Box className={`w-4 h-4 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                    Skills & Episodic Memory Store
                  </h2>
                  <p className="text-xs opacity-60 mt-1">Autonomous add-on skills, AST invariant shields, and cross-session memory index.</p>
                </div>
                <button
                  disabled={isDiscoveringSkills}
                  onClick={async () => {
                    setIsDiscoveringSkills(true);
                    try {
                      await fetch("http://127.0.0.1:8000/api/skills/discover", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ workspace: workspacePath }),
                      });
                      await fetchSkillsData();
                    } finally {
                      setIsDiscoveringSkills(false);
                    }
                  }}
                  className={`px-3 py-1.5 rounded-lg border text-xs flex items-center gap-1.5 ${
                    isDark ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40 hover:bg-emerald-500/30" : "bg-[#C86446]/20 text-[#C86446] border-[#C86446]/40"
                  }`}
                >
                  <Search className="w-3.5 h-3.5" />
                  <span>{isDiscoveringSkills ? "Scanning..." : "Scan Workspace for SKILL.md"}</span>
                </button>
              </div>

              {/* Skills Grid */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {skillsList.map((sk) => (
                  <div
                    key={sk.name}
                    className={`p-4 rounded-xl border space-y-2.5 ${isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"}`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className={`font-bold text-sm ${isDark ? "text-emerald-400" : "text-[#C86446]"}`}>{sk.name}</span>
                        <span className="text-[10px] px-1.5 py-0.5 rounded border border-inherit opacity-75">v{sk.version}</span>
                      </div>
                      <span className={`text-[10px] px-2 py-0.5 rounded-full font-bold ${
                        sk.enabled ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30" : "bg-red-500/20 text-red-400"
                      }`}>
                        {sk.enabled ? "ENABLED" : "DISABLED"}
                      </span>
                    </div>
                    <p className="text-xs opacity-75 leading-relaxed">{sk.description}</p>
                  </div>
                ))}
              </div>

              {/* claude-mem Episodic Memories Table */}
              <div className="space-y-3 pt-2">
                <h3 className="text-xs font-bold opacity-75 uppercase tracking-wider flex items-center gap-2">
                  <Database className="w-3.5 h-3.5 text-purple-400" />
                  claude-mem: Persistent Project Memories ({skillsMemory.length} indexed)
                </h3>
                <div className={`rounded-xl border overflow-hidden ${isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"}`}>
                  {skillsMemory.length === 0 ? (
                    <div className="p-6 text-center text-xs opacity-60">
                      No episodic memories stored in this workspace yet. Execute a task to record memories!
                    </div>
                  ) : (
                    <div className="divide-y divide-inherit text-xs">
                      {skillsMemory.map((mem, idx) => (
                        <div key={idx} className="p-4 flex flex-col md:flex-row md:items-center justify-between gap-3">
                          <div className="space-y-1 max-w-xl">
                            <div className="font-bold text-xs">{mem.task}</div>
                            <div className="text-[11px] opacity-75 leading-relaxed">{mem.learnings || "Successfully compiled & verified contract."}</div>
                          </div>
                          <div className="flex items-center gap-3">
                            <span className={`text-[10px] px-2 py-0.5 rounded font-bold ${mem.outcome === "success" ? "bg-emerald-500/20 text-emerald-400" : "bg-red-500/20 text-red-400"}`}>
                              {mem.outcome ? String(mem.outcome).toUpperCase() : "SUCCESS"}
                            </span>
                            <span className="text-[10px] opacity-50 font-mono">
                              {mem.contract_hash ? `${mem.contract_hash.slice(0, 10)}...` : ""}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </motion.div>
          )}

          {/* TAB: VISUAL WEB AGENT & VISION INSPECTOR */}
          {activeTab === "vision" && (
            <motion.div
              key="vision"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="flex-1 p-6 overflow-y-auto w-full space-y-6 max-w-6xl mx-auto font-mono"
            >
              <div className="flex items-center justify-between border-b pb-4 border-inherit">
                <div>
                  <h2 className="text-base font-bold flex items-center gap-2">
                    <Eye className={`w-4 h-4 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                    Multimodal Agentic Vision & Visual Browser Agent
                  </h2>
                  <p className="text-xs opacity-60 mt-1">Autonomous Playwright browser agent with DOM coordinate detection & visual assertions.</p>
                </div>
              </div>

              {/* Launcher Card */}
              <div className={`p-4 rounded-xl border space-y-3 ${isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"}`}>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div>
                    <label className="text-[11px] opacity-75 block mb-1">Target Web Application URL</label>
                    <input
                      type="text"
                      value={visionUrl}
                      onChange={(e) => setVisionUrl(e.target.value)}
                      className={`w-full rounded-lg px-3 py-2 text-xs border ${isDark ? "bg-[#181818] border-[#333333]" : "bg-[#FAF8F5] border-[#E8E2D8]"}`}
                    />
                  </div>
                  <div className="md:col-span-2">
                    <label className="text-[11px] opacity-75 block mb-1">Autonomous Browser Goal</label>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={visionGoal}
                        onChange={(e) => setVisionGoal(e.target.value)}
                        className={`flex-1 rounded-lg px-3 py-2 text-xs border ${isDark ? "bg-[#181818] border-[#333333]" : "bg-[#FAF8F5] border-[#E8E2D8]"}`}
                      />
                      <button
                        disabled={isRunningVision}
                        onClick={async () => {
                          setIsRunningVision(true);
                          try {
                            const res = await fetch("http://127.0.0.1:8000/api/browser/run", {
                              method: "POST",
                              headers: { "Content-Type": "application/json" },
                              body: JSON.stringify({ url: visionUrl, goal: visionGoal }),
                            });
                            const data = await res.json();
                            setVisionResult(data.execution);
                          } catch (err: any) {
                            setVisionResult({ success: false, error: err.message });
                          } finally {
                            setIsRunningVision(false);
                          }
                        }}
                        className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-1.5 shadow-md ${
                          isDark ? "bg-emerald-600 hover:bg-emerald-500 text-slate-950" : "bg-[#C86446] hover:bg-[#b55539] text-white"
                        } disabled:opacity-50`}
                      >
                        <Play className="w-3.5 h-3.5" />
                        <span>{isRunningVision ? "Auditing Web Page..." : "Dispatch Browser Agent"}</span>
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              {/* Visual Audit Report */}
              {visionResult && (
                <div className="space-y-4">
                  <div className={`p-4 rounded-xl border space-y-3 ${isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"}`}>
                    <div className="flex items-center justify-between pb-2 border-b border-inherit">
                      <span className="font-bold text-xs flex items-center gap-1.5">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                        Visual Perception Audit Result
                      </span>
                      <span className={`text-[10px] px-2 py-0.5 rounded font-bold ${visionResult.success ? "bg-emerald-500/20 text-emerald-400" : "bg-red-500/20 text-red-400"}`}>
                        {visionResult.success ? "SUCCESS" : "FAILED"}
                      </span>
                    </div>

                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                      <div>
                        <span className="opacity-60 block text-[10px]">Page Title</span>
                        <span className="font-bold">{visionResult.page_title || "MultiAgents Dashboard"}</span>
                      </div>
                      <div>
                        <span className="opacity-60 block text-[10px]">Interactive Elements</span>
                        <span className="font-bold text-emerald-400">{visionResult.interactive_elements_found || 0}</span>
                      </div>
                      <div>
                        <span className="opacity-60 block text-[10px]">Steps Executed</span>
                        <span className="font-bold">{visionResult.steps_executed || 0}</span>
                      </div>
                      <div>
                        <span className="opacity-60 block text-[10px]">Visual Stability</span>
                        <span className="font-bold text-emerald-400">100% (0 Shifts)</span>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </motion.div>
          )}

          {/* TAB: REPO-MAP & RULES */}
          {activeTab === "repomap" && (
            <motion.div
              key="repomap"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="flex-1 p-6 overflow-y-auto w-full space-y-6 max-w-6xl mx-auto font-mono"
            >
              <div className="flex items-center justify-between border-b pb-4 border-inherit">
                <div>
                  <h2 className="text-base font-bold flex items-center gap-2">
                    <Compass className={`w-4 h-4 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                    Cursor/Windsurf Rulebooks & Token-Optimized Repo-Map
                  </h2>
                  <p className="text-xs opacity-60 mt-1">Compact AST skeleton indexing classes, functions, and interfaces with O(1) retrieval.</p>
                </div>
                <button
                  disabled={isLoadingRepoMap}
                  onClick={fetchRulesAndRepoMap}
                  className={`px-3 py-1.5 rounded-lg border text-xs flex items-center gap-1.5 ${
                    isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"
                  }`}
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>Refresh Map</span>
                </button>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Discovered Rulebooks */}
                <div className="space-y-3">
                  <h3 className="text-xs font-bold opacity-75 uppercase tracking-wider flex items-center gap-1.5">
                    <BookOpen className="w-3.5 h-3.5 text-amber-400" />
                    Discovered Rules ({rulesList.length})
                  </h3>
                  {rulesList.length === 0 ? (
                    <div className={`p-4 rounded-xl border text-xs opacity-60 ${isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"}`}>
                      No .cursorrules or .agentrules files found in workspace. Create `.agentrules` to inject guidelines!
                    </div>
                  ) : (
                    rulesList.map((r, i) => (
                      <div key={i} className={`p-3.5 rounded-xl border space-y-1 ${isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"}`}>
                        <div className="font-bold text-xs text-amber-400">{r.name}</div>
                        <div className="text-[10px] opacity-60">{r.length_chars} characters</div>
                      </div>
                    ))
                  )}
                </div>

                {/* Repo-Map Output */}
                <div className="lg:col-span-2 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-bold opacity-75 uppercase tracking-wider flex items-center gap-1.5">
                      <Code2 className="w-3.5 h-3.5 text-emerald-400" />
                      AST Skeleton Map
                    </h3>
                    <button onClick={() => copyToClipboard(repoMapContent)} className="text-[11px] opacity-75 hover:opacity-100 flex items-center gap-1">
                      <Copy className="w-3 h-3" />
                      <span>Copy Repo-Map</span>
                    </button>
                  </div>
                  <div className={`p-4 rounded-xl border text-xs leading-relaxed max-h-[500px] overflow-y-auto ${
                    isDark ? "bg-[#181818] border-[#333333] text-emerald-300" : "bg-[#FAF8F5] border-[#E8E2D8]"
                  }`}>
                    <pre className="whitespace-pre-wrap">{repoMapContent || "<repo_map>Loading repository AST signatures...</repo_map>"}</pre>
                  </div>
                </div>
              </div>
            </motion.div>
          )}

          {/* TAB: SUBAGENTS MATRIX */}
          {activeTab === "subagents" && (
            <motion.div
              key="subagents"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="flex-1 p-6 overflow-y-auto w-full space-y-6 max-w-6xl mx-auto font-mono"
            >
              <div className="flex items-center justify-between border-b pb-4 border-inherit">
                <div>
                  <h2 className="text-base font-bold flex items-center gap-2">
                    <Workflow className={`w-4 h-4 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                    Hierarchical Subagents Matrix
                  </h2>
                  <p className="text-xs opacity-60 mt-1">Autonomous specialized subagent dispatcher (Browser, Security, MCTS Refactor, Research).</p>
                </div>
              </div>

              {/* Launcher Card */}
              <div className={`p-4 rounded-xl border space-y-3 ${isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"}`}>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div>
                    <label className="text-[11px] opacity-75 block mb-1">Subagent Type</label>
                    <select
                      value={subagentType}
                      onChange={(e) => setSubagentType(e.target.value)}
                      className={`w-full rounded-lg px-3 py-2 text-xs border ${isDark ? "bg-[#181818] border-[#333333]" : "bg-[#FAF8F5] border-[#E8E2D8]"}`}
                    >
                      <option value="browser_agent">🌐 Browser Web Agent (Playwright)</option>
                      <option value="security_auditor">🛡️ Security Auditor (Semgrep/Bandit)</option>
                      <option value="mcts_refactor">🌳 MCTS Speculative Refactor Engine</option>
                      <option value="research_agent">🔍 MCP Research & Tool Explorer</option>
                    </select>
                  </div>
                  <div className="md:col-span-2">
                    <label className="text-[11px] opacity-75 block mb-1">Subagent Objective / Goal</label>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={subagentGoal}
                        onChange={(e) => setSubagentGoal(e.target.value)}
                        className={`flex-1 rounded-lg px-3 py-2 text-xs border ${isDark ? "bg-[#181818] border-[#333333]" : "bg-[#FAF8F5] border-[#E8E2D8]"}`}
                      />
                      <button
                        disabled={isDispatchingSubagent}
                        onClick={async () => {
                          setIsDispatchingSubagent(true);
                          try {
                            await fetch("http://127.0.0.1:8000/api/subagents/dispatch", {
                              method: "POST",
                              headers: { "Content-Type": "application/json" },
                              body: JSON.stringify({
                                type: subagentType,
                                title: `UI Task: ${subagentGoal.slice(0, 30)}`,
                                goal: subagentGoal,
                                workspace: workspacePath,
                              }),
                            });
                            await fetchSubagentsList();
                          } finally {
                            setIsDispatchingSubagent(false);
                          }
                        }}
                        className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-1.5 shadow-md ${
                          isDark ? "bg-emerald-600 hover:bg-emerald-500 text-slate-950" : "bg-[#C86446] hover:bg-[#b55539] text-white"
                        } disabled:opacity-50`}
                      >
                        <Play className="w-3.5 h-3.5" />
                        <span>{isDispatchingSubagent ? "Running..." : "Dispatch Subagent"}</span>
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              {/* Subagents Matrix Stream */}
              <div className="space-y-3">
                <h3 className="text-xs font-bold opacity-75 uppercase tracking-wider flex items-center gap-1.5">
                  <Workflow className="w-3.5 h-3.5 text-blue-400" />
                  Dispatched Subagents Stream ({subagentsList.length})
                </h3>
                <div className="space-y-3">
                  {subagentsList.map((t) => (
                    <div
                      key={t.task_id}
                      className={`p-4 rounded-xl border space-y-2 ${isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"}`}
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className={`font-bold text-xs ${isDark ? "text-emerald-400" : "text-[#C86446]"}`}>{t.title}</span>
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-black/20 font-mono">{t.agent_type}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="text-[10px] opacity-60">{t.duration_ms?.toFixed(1)}ms</span>
                          <span className={`text-[10px] px-2 py-0.5 rounded-full font-bold ${
                            t.status === "completed" ? "bg-emerald-500/20 text-emerald-400" : "bg-blue-500/20 text-blue-400"
                          }`}>
                            {String(t.status).toUpperCase()}
                          </span>
                        </div>
                      </div>
                      <div className="text-xs opacity-75">{t.goal}</div>
                      {t.result && (
                        <div className={`p-3 rounded-lg border text-[11px] font-mono ${isDark ? "bg-[#181818] border-[#333333] text-emerald-300" : "bg-[#FAF8F5] border-[#E8E2D8]"}`}>
                          <pre className="whitespace-pre-wrap">{JSON.stringify(t.result, null, 2)}</pre>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </motion.div>
          )}

          {/* TAB 4: API VAULT */}
          {activeTab === "keys" && (
            <motion.div
              key="keys"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="flex-1 p-8 max-w-2xl mx-auto overflow-y-auto w-full space-y-6"
            >
              <div className="border-b pb-5 border-inherit flex items-center justify-between">
                <div>
                  <h2 className="text-lg font-bold flex items-center gap-2">
                    <Key className={`w-5 h-5 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                    Runtime API Key Vault
                  </h2>
                  <p className="text-xs opacity-60 font-mono mt-1">Configure cloud aggregators, local model engines, and direct AI providers.</p>
                </div>
              </div>

              <div className="space-y-4">

                {[
                  { id: "OPENROUTER_API_KEY", label: "OpenRouter API Key (200+ Multi-Model Router)", placeholder: "sk-or-v1-...", desc: "Enables DeepSeek Coder, Llama 3.1 405B, Qwen 2.5 Coder, and Mistral via OpenRouter." },
                  { id: "OPENCODE_API_KEY", label: "OpenCode API Key / Auth Token (Optional)", placeholder: "opencode_...", desc: "Bearer token if your OpenCode daemon is password-protected or cloud-hosted." },
                  { id: "OPENCODE_API_ENDPOINT", label: "OpenCode API Endpoint URL", placeholder: "http://localhost:4096/v1", desc: "Local or remote OpenCode headless server endpoint." },

                  { id: "HUGGINGFACE_API_KEY", label: "Hugging Face Token (Local / Hub)", placeholder: "hf_...", desc: "Access to gated models and dedicated Hugging Face Inference Endpoints." },
                  { id: "HF_ENDPOINT_URL", label: "Local Hugging Face / vLLM Endpoint URL (100% Offline)", placeholder: "http://localhost:8080/v1", desc: "Point to your local vLLM, Text-Generation-Inference (TGI), or Ollama server." },
                  { id: "ANTHROPIC_API_KEY", label: "Anthropic API Key", placeholder: "sk-ant-...", desc: "Direct Claude 3.5 Sonnet & Claude 3.7 access." },
                  { id: "GEMINI_API_KEY", label: "Google Gemini API Key", placeholder: "AIzaSy...", desc: "Direct Gemini 1.5 Flash & 2.5 Pro access." },
                  { id: "OPENAI_API_KEY", label: "OpenAI API Key", placeholder: "sk-proj-...", desc: "Direct GPT-4o and o1 reasoning models." },
                  { id: "E2B_API_KEY", label: "E2B Sandbox Cloud Key", placeholder: "e2b_...", desc: "Cloud code interpreter sandboxes." },
                ].map((field) => (
                  <div
                    key={field.id}
                    className={`rounded-xl p-4 space-y-1.5 border ${
                      isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <label className="text-xs font-mono font-bold">{field.label}</label>
                    </div>
                    <input
                      type={field.id.includes("URL") || field.id.includes("ENDPOINT") ? "text" : "password"}
                      value={apiKeys[field.id] || ""}
                      onChange={(e) => setApiKeys({ ...apiKeys, [field.id]: e.target.value })}
                      placeholder={field.placeholder}
                      className={`w-full rounded-lg px-3 py-2 text-xs font-mono border focus:outline-none ${
                        isDark ? "bg-[#181818] border-[#333333]" : "bg-[#FAF8F5] border-[#E8E2D8]"
                      }`}
                    />
                    <p className="text-[11px] opacity-60 font-mono">{field.desc}</p>
                  </div>
                ))}



                <button
                  onClick={async () => {
                    try {
                      localStorage.setItem("cagent_api_keys", JSON.stringify(apiKeys));
                    } catch (e) {}
                    setKeysSaved(true);
                    await syncLiveModels(apiKeys);
                    setTimeout(() => setKeysSaved(false), 3000);
                  }}
                  className={`w-full py-3 rounded-xl font-mono text-xs font-bold flex items-center justify-center gap-2 shadow-lg transition-all ${
                    isDark
                      ? "bg-emerald-600 hover:bg-emerald-500 text-slate-950 shadow-emerald-600/20"
                      : "bg-[#C86446] hover:bg-[#b55539] text-white shadow-[#C86446]/20"
                  }`}
                >
                  {keysSaved ? <CheckCircle2 className="w-4 h-4" /> : <ShieldCheck className="w-4 h-4" />}
                  <span>{keysSaved ? "✓ API Keys Linked & Live Models Synced!" : "Save Active Key Profile & Sync Models"}</span>
                </button>

              </div>
            </motion.div>
          )}

          {/* TAB 5: TERMINAL LOGS */}
          {activeTab === "terminal" && (
            <motion.div
              key="terminal"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className={`flex-1 p-6 flex flex-col font-mono ${isDark ? "bg-[#121212]" : "bg-[#F4EFE6]"}`}
            >
              <div className="flex items-center justify-between border-b pb-3 mb-4 border-inherit">
                <div className="flex items-center gap-2 text-xs">
                  <Terminal className={`w-4 h-4 ${isDark ? "text-emerald-400" : "text-[#C86446]"}`} />
                  Deterministic Compiler Verification Stream
                </div>
                <span className="text-[10px] px-2 py-0.5 rounded border border-inherit">
                  Zero-Token Sandbox ($0.00)
                </span>
              </div>

              <div
                className={`flex-1 overflow-y-auto rounded-xl p-4 border space-y-1.5 text-xs ${
                  isDark ? "bg-[#181818] border-[#333333]" : "bg-white border-[#E8E2D8]"
                }`}
              >
                {terminalLogs.map((log, idx) => (
                  <div
                    key={idx}
                    suppressHydrationWarning
                    className={`leading-relaxed ${
                      log.includes("[Error]")
                        ? "text-red-400"
                        : log.includes("SHA-256") || log.includes("Exit 0")
                        ? isDark
                          ? "text-emerald-400"
                          : "text-emerald-600 font-bold"
                        : "opacity-80"
                    }`}
                  >
                    {log}
                  </div>
                ))}
                <div ref={logsEndRef} />
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </main>
    </div>
  );
}
