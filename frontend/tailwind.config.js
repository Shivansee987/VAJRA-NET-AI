import formsPlugin from "@tailwindcss/forms";

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "var(--bg-canvas)",
        "ink-2": "var(--bg-secondary)",
        panel: "var(--bg-surface)",
        elevated: "var(--bg-protocol)",
        sidebar: "var(--bg-sidebar)",
        nav: "var(--bg-nav)",
        cyan: "var(--accent-primary)",
        cta: "var(--accent-cta)",
        astra: "var(--accent-secondary)",
        mint: "var(--status-success)",
        amber: {
          astra: "var(--status-warning)",
        },
        danger: "var(--status-danger)",
        line: "var(--border-subtle)",
        "line-active": "var(--border-active)",
      },
      fontFamily: {
        sans: ["Inter", "Manrope", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["DM Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      borderRadius: {
        lg: "8px",
        xl: "10px",
        "2xl": "12px",
      },
      boxShadow: {
        glow: "none",
        card: "var(--shadow-card)",
        elevated: "var(--shadow-elevated)",
      },
    },
  },
  plugins: [formsPlugin],
};
