import formsPlugin from "@tailwindcss/forms";

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#07111c",
        panel: "#0d1a27",
        cyan: "#58d7ea",
        mint: "#8ce0b5",
        line: "rgba(172, 202, 220, 0.12)",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      boxShadow: {
        glow: "0 0 36px rgba(88, 215, 234, 0.12)",
      },
    },
  },
  plugins: [formsPlugin],
};
