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
          bg: '#F7F4EF',          // Warm alabaster paper
          muted: '#EFECE5',       // Soft oatmeal recessed surface
          card: '#FFFFFF',
          border: '#E6DFD5',      // Soft warm hairline divider
          darkBorder: '#2A2622',  // Crisp obsidian-umber border
          accent: '#B85D36',      // Warm terracotta primary
          accentHover: '#9E4B28',
          accentDark: '#E08A63',  // Luminous terracotta for dark mode
          accentDarkHover: '#EA9B76',
          accentLight: '#FBF0EB', // Soft terracotta tint
          warm: '#D49A4E',        // Honey amber secondary
          leather: '#2C241E',
          text: '#1F1A17',        // Deep espresso ink
          subtext: '#6E655F',     // Muted warm clay
          darkBg: '#11100E',      // Deep warm obsidian
          darkCard: '#181614',    // Elevated dark surface
          darkText: '#FAF7F2',    // Warm chalk white
          darkSubtext: '#A89F96', // Balanced muted dark text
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
