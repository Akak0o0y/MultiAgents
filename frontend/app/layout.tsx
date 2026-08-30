import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MultiAgents Telemetry Dashboard",
  description: "Real-Time Contract-Driven Multi-Agent Execution & Zero-Token Verification Stream",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-[#0a0d14] text-slate-100 antialiased selection:bg-cyan-500 selection:text-white">
        {children}
      </body>
    </html>
  );
}
