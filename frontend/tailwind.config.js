/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Vazirmatn', 'Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      colors: {
        navy: {
          50: '#eef2f8',
          100: '#d7e1ee',
          200: '#b0c3dd',
          300: '#89a5cc',
          400: '#4d75a8',
          500: '#1f4a80',
          600: '#143566',
          700: '#102a52',
          800: '#0d2143',
          900: '#0b1e3d',
          950: '#071428',
        },
        accent: {
          50: '#eff6ff',
          100: '#dbeafe',
          200: '#bfdbfe',
          300: '#93c5fd',
          400: '#60a5fa',
          500: '#3b82f6',
          600: '#2563eb',
          700: '#1d4ed8',
          800: '#1e40af',
          900: '#1e3a8a',
        },
        surface: {
          light: '#f7f9fc',
          card: '#ffffff',
          dark: '#0f1b2e',
          'dark-card': '#162436',
        },
      },
      boxShadow: {
        card: '0 1px 2px 0 rgba(11,30,61,0.06), 0 4px 16px -4px rgba(11,30,61,0.10)',
        'card-dark': '0 1px 2px 0 rgba(0,0,0,0.3), 0 8px 24px -6px rgba(0,0,0,0.45)',
      },
      borderRadius: {
        xl2: '1.25rem',
      },
      backgroundImage: {
        'hero-gradient': 'linear-gradient(135deg, #0b1e3d 0%, #143566 45%, #2563eb 100%)',
      },
    },
  },
  plugins: [],
};
