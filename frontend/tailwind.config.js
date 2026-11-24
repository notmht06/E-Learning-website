/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        book: {
          bg: '#FFFFFF',          // Crisp pure white canvas
          muted: '#F6F7F9',       // Cool ivory-slate alternating band
          card: '#FFFFFF',
          border: '#E5E7EB',      // Crisp 1px hairline border
          darkBorder: '#23252A',  // Crisp 1px obsidian border
          accent: '#1B3B6F',      // Nishapur mineral lapis
          accentHover: '#142D57',
          accentDark: '#6B94E8',  // Luminous lapis for dark mode
          accentDarkHover: '#89ACFA',
          accentLight: '#EEF2F9', // Soft lapis tint
          warm: '#B47B38',        // Warm bronze secondary accent
          warmDark: '#D4A15E',
          leather: '#1B3B6F',
          text: '#111827',        // Deep charcoal ink
          subtext: '#4B5563',     // Muted reading tone
          darkBg: '#0C0D0E',      // Deep pure obsidian
          darkCard: '#141518',    // Elevated dark surface
          darkText: '#F4F4F6',    // Matte chalk white
          darkSubtext: '#9CA3AF', // Balanced muted dark text
        }
      },
      fontFamily: {
        sans: ['Dana', 'var(--font-vazirmatn)', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
        vazir: ['var(--font-vazirmatn)', 'Dana', 'sans-serif'],
        lalezar: ['var(--font-lalezar)', 'serif'],
        serif: ['Dana', 'serif'],
        mono: ['Dana', 'monospace'],
        bookTitle: ['Dana', 'serif'],
        quote: ['Dana', 'serif'],
        enTitle: ['Dana', 'serif'],
      },
      keyframes: {
        // Live-playback indicator: scales a fixed-height bar (transform only, no layout work)
        equalizer: {
          '0%, 100%': { transform: 'scaleY(0.35)' },
          '50%': { transform: 'scaleY(1)' },
        },
      },
      animation: {
        equalizer: 'equalizer 900ms cubic-bezier(0.22, 1, 0.36, 1) infinite',
      },
      boxShadow: {
        'book-3d': '-10px 14px 30px -4px rgba(28, 27, 26, 0.25), -2px 4px 10px -2px rgba(28, 27, 26, 0.12)',
        'book-hover': '-16px 22px 42px -4px rgba(28, 27, 26, 0.35), -4px 6px 14px -2px rgba(28, 27, 26, 0.18)',
        'soft': '0 8px 30px -4px rgba(0, 0, 0, 0.04), 0 2px 10px -2px rgba(0, 0, 0, 0.02)',
        'pill': '0 8px 24px -2px rgba(0, 0, 0, 0.08)',
      }
    },
  },
  plugins: [],
};
