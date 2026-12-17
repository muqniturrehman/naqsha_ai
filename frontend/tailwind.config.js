/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: { DEFAULT: '#1f2937', soft: '#4b5563', muted: '#9ca3af' },
        surface: { DEFAULT: '#ffffff', panel: '#f9fafb', hover: '#f3f4f6' },
        line: '#e5e7eb',
        brand: { DEFAULT: '#0f766e', soft: '#99f6e4' },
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
