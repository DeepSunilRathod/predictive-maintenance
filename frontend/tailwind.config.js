/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        base: {
          950: "rgb(var(--color-base-950) / <alpha-value>)",
          900: "rgb(var(--color-base-900) / <alpha-value>)",
          800: "rgb(var(--color-base-800) / <alpha-value>)",
          700: "rgb(var(--color-base-700) / <alpha-value>)",
          600: "rgb(var(--color-base-600) / <alpha-value>)",
          500: "rgb(var(--color-base-500) / <alpha-value>)",
          400: "rgb(var(--color-base-400) / <alpha-value>)",
          300: "rgb(var(--color-base-300) / <alpha-value>)",
          100: "rgb(var(--color-base-100) / <alpha-value>)",
        },
        signal: {
          teal: "rgb(var(--color-signal-teal) / <alpha-value>)",
          amber: "rgb(var(--color-signal-amber) / <alpha-value>)",
          red: "rgb(var(--color-signal-red) / <alpha-value>)",
          blue: "rgb(var(--color-signal-blue) / <alpha-value>)",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};