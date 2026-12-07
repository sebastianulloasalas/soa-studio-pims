/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["class", '[data-theme="dark"]'],
  theme: {
    extend: {
      fontFamily: { display: ['"Bricolage Grotesque"', "system-ui", "sans-serif"], sans: ["Figtree", "system-ui", "sans-serif"] },
      colors: {
        bg: "rgb(var(--bg) / <alpha-value>)", bg2: "rgb(var(--bg2) / <alpha-value>)", ink: "rgb(var(--ink) / <alpha-value>)",
        mut: "rgb(var(--mut) / <alpha-value>)", line: "rgb(var(--line) / <alpha-value>)",
        acc: "rgb(var(--acc) / <alpha-value>)", acc2: "rgb(var(--acc2) / <alpha-value>)",
        org: "rgb(var(--org) / <alpha-value>)", per: "rgb(var(--per) / <alpha-value>)",
        fis: "rgb(var(--fis) / <alpha-value>)", tec: "rgb(var(--tec) / <alpha-value>)",
        bad: "rgb(var(--bad) / <alpha-value>)", ok: "rgb(var(--ok) / <alpha-value>)",
      },
    },
  },
  plugins: [],
};
