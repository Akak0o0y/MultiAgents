"use client";

import React from "react";

export function AmbientOrbs({ theme }: { theme: "vs-dark" | "claude-light" }) {
  const isDark = theme === "vs-dark";

  return (
    <div className="absolute inset-0 pointer-events-none overflow-hidden z-0">
      {/* Orb 1: Emerald / Teal Glow */}
      <div
        className={`absolute -top-24 -left-24 w-[450px] h-[450px] rounded-full blur-[110px] opacity-40 animate-orb-float-1 transition-colors duration-700 ${
          isDark
            ? "bg-gradient-to-tr from-emerald-600 via-teal-500 to-cyan-700"
            : "bg-gradient-to-tr from-emerald-400 via-teal-300 to-amber-200 opacity-30"
        }`}
      />

      {/* Orb 2: Claude Terracotta / VS Blue Glow */}
      <div
        className={`absolute top-1/3 -right-32 w-[520px] h-[520px] rounded-full blur-[130px] opacity-35 animate-orb-float-2 transition-colors duration-700 ${
          isDark
            ? "bg-gradient-to-br from-blue-700 via-indigo-600 to-cyan-500"
            : "bg-gradient-to-br from-[#E27D60] via-[#E8A87C] to-[#C38D9E] opacity-25"
        }`}
      />

      {/* Orb 3: Bottom Ambient Center */}
      <div
        className={`absolute -bottom-32 left-1/3 w-[500px] h-[500px] rounded-full blur-[120px] opacity-30 animate-orb-float-3 transition-colors duration-700 ${
          isDark
            ? "bg-gradient-to-r from-emerald-800 via-blue-900 to-purple-900"
            : "bg-gradient-to-r from-amber-300 via-orange-200 to-emerald-200 opacity-20"
        }`}
      />
    </div>
  );
}
