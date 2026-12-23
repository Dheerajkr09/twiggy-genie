/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        twiggy: {
          orange: '#FC8019',
          dark: '#282C3F',
          gray: '#686B78',
        }
      }
    },
  },
  plugins: [],
}
