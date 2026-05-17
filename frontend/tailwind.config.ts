import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "#f7f7f4",
        foreground: "#1d2522",
        muted: "#eef0ea",
        border: "#d8ddd1",
        primary: "#0f766e",
        accent: "#c46a2f"
      },
      boxShadow: {
        soft: "0 10px 35px rgba(29, 37, 34, 0.08)"
      }
    }
  },
  plugins: []
};

export default config;
