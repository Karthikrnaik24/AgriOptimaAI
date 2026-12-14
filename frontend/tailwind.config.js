/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        agri: {
          bg: '#070D0B',
          sidebar: '#0A120F',
          card: '#101C16',
          surface: '#101C16',
          surfaceAlt: '#14241C',
          border: '#1B3025',
          emerald: '#22C55E',
          lime: '#84CC16',
          cyan: '#38BDF8',
          warning: '#F59E0B',
          amber: '#F59E0B',
          text: '#F8FAFC',
          secondary: '#94A3B8',
          muted: '#94A3B8',
        },
      },
      boxShadow: {
        panel: '0 8px 30px rgba(0, 0, 0, 0.35)',
      },
    },
  },
  plugins: [],
};
