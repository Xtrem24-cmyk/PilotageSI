/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        border: "hsl(214 32% 91%)",
        primary: { DEFAULT: "hsl(199 89% 30%)", foreground: "hsl(0 0% 100%)" },
        muted: { DEFAULT: "hsl(210 40% 96%)", foreground: "hsl(215 25% 40%)" },
        destructive: { DEFAULT: "hsl(0 72% 45%)", foreground: "hsl(0 0% 100%)" },
        warning: "hsl(38 92% 50%)",
        success: "hsl(142 71% 35%)",
      },
      fontSize: {
        "2xs": ["0.6875rem", { lineHeight: "1rem" }],
      },
    },
  },
  plugins: [],
};
