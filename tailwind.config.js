/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        border: "hsl(240 3.7% 15.9%)",
        background: "hsl(240 10% 3.9%)",
        surface: "hsl(240 5.9% 10%)",
        surfaceMuted: "hsl(240 3.7% 15.9%)",
        foreground: "hsl(0 0% 98%)",
        muted: "hsl(240 5% 64.9%)",
      },
      fontFamily: {
        sans: ["Inter", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
    },
  },
  plugins: [],
};

