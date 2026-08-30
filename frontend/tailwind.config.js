/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: "class",
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./hooks/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // VS Code Dark Palette
        vs: {
          bg: "#181818",
          editor: "#1e1e1e",
          sidebar: "#252526",
          border: "#333333",
          active: "#094771",
          blue: "#007acc",
          text: "#cccccc",
          muted: "#858585",
        },
        // Claude Warm Ivory Palette
        claude: {
          bg: "#FAF8F5",
          card: "#FFFFFF",
          surface: "#F4EFE6",
          border: "#E8E2D8",
          text: "#2D2820",
          muted: "#736B5E",
          terracotta: "#C86446",
          amber: "#D97706",
          emerald: "#059669",
        },
      },
      animation: {
        "orb-float-1": "orbFloat1 18s ease-in-out infinite alternate",
        "orb-float-2": "orbFloat2 24s ease-in-out infinite alternate",
        "orb-float-3": "orbFloat3 20s ease-in-out infinite alternate",
        "beam-pulse": "beamPulse 3s linear infinite",
      },
      keyframes: {
        orbFloat1: {
          "0%": { transform: "translate(0px, 0px) scale(1)" },
          "50%": { transform: "translate(80px, 60px) scale(1.15)" },
          "100%": { transform: "translate(-50px, 100px) scale(0.9)" },
        },
        orbFloat2: {
          "0%": { transform: "translate(0px, 0px) scale(1.1)" },
          "50%": { transform: "translate(-70px, -50px) scale(0.95)" },
          "100%": { transform: "translate(60px, -80px) scale(1.05)" },
        },
        orbFloat3: {
          "0%": { transform: "translate(0px, 0px) scale(0.9)" },
          "50%": { transform: "translate(50px, -70px) scale(1.2)" },
          "100%": { transform: "translate(-60px, 40px) scale(1)" },
        },
        beamPulse: {
          "0%": { strokeDashoffset: "100" },
          "100%": { strokeDashoffset: "0" },
        },
      },
    },
  },
  plugins: [],
};
