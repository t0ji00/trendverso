/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Outfit", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      colors: {
        obsidian: "#07070b",
        panel: "#101018",
        claude: "#a78bfa",
        agy: "#34d399",
        amberpulse: "#ff8a3d",
      },
    },
  },
  plugins: [],
};
