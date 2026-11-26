import type { Config } from "tailwindcss";
export default {
  content: ["./src/**/*.{ts,tsx}"],
  theme: { extend: {
    colors: { midnight: "#101820", slate2: "#172A36", lime: "#D5FF45", paper: "#F2F5F3", signal: "#38BDF8", amber2: "#F59E0B" },
    fontFamily: {
      heading: ["Fraunces", "Noto Serif Devanagari", "Noto Serif Kannada", "serif"],
      sans: ["Noto Sans", "Noto Sans Devanagari", "Noto Sans Kannada", "sans-serif"],
    },
  } },
  plugins: [],
} satisfies Config;
