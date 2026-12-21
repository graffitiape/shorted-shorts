/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#142039",
        canvas: "#F5F2EC",
        paper: "#FFFEFB",
        coral: "#ED6237",
        sage: "#7E9C89",
      },
      boxShadow: {
        soft: "0 18px 45px rgba(20, 32, 57, 0.08)",
      },
    },
  },
  plugins: [],
}

