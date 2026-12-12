import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-ui)", "system-ui", "sans-serif"],
      },
      colors: {
        ink: { 900: "#0b0f14", 800: "#111823", 700: "#18212e", 600: "#222e3f" },
        gain: "#16a34a",
        loss: "#dc2626",
      },
    },
  },
  plugins: [],
};
export default config;
