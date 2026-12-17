/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: { DEFAULT: '#18211f', soft: '#4a5552', muted: '#8a928f' },
        surface: { DEFAULT: '#ffffff', panel: '#f4f3ef', hover: '#f1f0ec' },
        paper: '#faf9f6',
        line: '#e7e5e0',
        brand: { DEFAULT: '#0f766e', soft: '#99f6e4', 50: '#effcf9', ink: '#0b2e2b' },
        pass: '#16a34a',
        warn: '#d97706',
        fail: '#dc2626',
        provisional: '#6366f1',
      },
      fontFamily: {
        sans: [
          'Inter', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif',
        ],
        urdu: ['Noto Nastaliq Urdu', 'serif'],
      },
    },
  },
  plugins: [],
};
