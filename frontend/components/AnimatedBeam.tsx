"use client";

import React from "react";
import { motion } from "framer-motion";

interface BeamProps {
  startX: number;
  startY: number;
  endX: number;
  endY: number;
  active?: boolean;
  theme: "vs-dark" | "claude-light";
}

export function AnimatedBeam({ startX, startY, endX, endY, active = false, theme }: BeamProps) {
  const isDark = theme === "vs-dark";
  const deltaX = endX - startX;
  const deltaY = endY - startY;
  const controlPointX = startX + deltaX * 0.5;
  const controlPointY = startY + deltaY * 0.1;
  const path = `M ${startX} ${startY} Q ${controlPointX} ${controlPointY} ${endX} ${endY}`;

  return (
    <svg className="absolute inset-0 w-full h-full pointer-events-none z-10 overflow-visible">
      <defs>
        <linearGradient id={`beam-grad-${startX}-${endX}-${startY}-${endY}`} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor={isDark ? "#10B981" : "#059669"} stopOpacity={active ? "0.8" : "0.2"} />
          <stop offset="50%" stopColor={isDark ? "#007ACC" : "#C86446"} stopOpacity={active ? "1" : "0.3"} />
          <stop offset="100%" stopColor={isDark ? "#38BDF8" : "#D97706"} stopOpacity={active ? "0.9" : "0.2"} />
        </linearGradient>
        <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="3" result="glow" />
          <feComposite in="SourceGraphic" in2="glow" operator="over" />
        </filter>
      </defs>
      {/* Background static path */}
      <path d={path} fill="none" stroke={isDark ? "#333333" : "#E8E2D8"} strokeWidth="1.5" strokeDasharray="4 4" />
      {/* Animated glowing laser beam */}
      {active && (
        <motion.path
          d={path}
          fill="none"
          stroke={`url(#beam-grad-${startX}-${endX}-${startY}-${endY})`}
          strokeWidth="2.5"
          filter="url(#glow)"
          strokeDasharray="16 24"
          initial={{ strokeDashoffset: 100 }}
          animate={{ strokeDashoffset: 0 }}
          transition={{ duration: 1.8, repeat: Infinity, ease: "linear" }}
        />
      )}
    </svg>
  );
}
