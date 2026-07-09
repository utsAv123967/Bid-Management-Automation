import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        canvas: "#f0f4f8",
        paper: "#ffffff",
        ink: "#1a2332",
        accent: "#3b5bdb",
        "accent-light": "#5c7cfa",
        "accent-dark": "#2b4acb",
        warm: "#fef3c7",
        line: "#e2e8f0",
        muted: "#64748b",
        navy: "#0f172a",
        "navy-light": "#1e293b",
        success: "#10b981",
        danger: "#ef4444",
        "danger-light": "#fef2f2",
        "danger-border": "#fecaca",
      },
      fontFamily: {
        display: ["var(--font-dm-serif)", "serif"],
        sans: ["var(--font-manrope)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        panel: "0 1px 3px rgba(0,0,0,0.08), 0 8px 24px rgba(0,0,0,0.04)",
        "panel-hover": "0 4px 12px rgba(0,0,0,0.1), 0 12px 32px rgba(0,0,0,0.06)",
        glow: "0 0 20px rgba(59, 91, 219, 0.15)",
      },
      keyframes: {
        rise: {
          "0%": { opacity: "0", transform: "translateY(12px)" },
          "100%": { opacity: "1", transform: "translateY(0px)" },
        },
        fadeIn: {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
        shimmer: {
          "0%": { backgroundPosition: "-200% 0" },
          "100%": { backgroundPosition: "200% 0" },
        },
        pulse_soft: {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.6" },
        },
      },
      animation: {
        rise: "rise 500ms ease-out",
        "fade-in": "fadeIn 300ms ease-out",
        shimmer: "shimmer 2s ease-in-out infinite",
        "pulse-soft": "pulse_soft 2s ease-in-out infinite",
      },
    },
  },
  plugins: [require("@tailwindcss/typography")],
};

export default config;
