/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        rail: {
          navy: "#0f2942",
          blue: "#1d4ed8",
          amber: "#d97706",
          emerald: "#059669",
          crimson: "#dc2626",
        },
      },
    },
  },
  plugins: [],
};
