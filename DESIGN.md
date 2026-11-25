# DESIGN.md — Hayat (حیات) Official Design System
> Inspired by `VoltAgent/awesome-design-md` (Linear + Stripe Press + Apple Music Classical).
> **Single Source of Visual Truth:** Every page, component, modal, badge, table, and state in this repository MUST strictly obey this specification.

## 1. Aesthetic Identity & Brand Persona
* **Platform Title:** پایگاه رسمی نشر آثار و دروس حجت الاسلام دکتر زنجیرزن حسینی (Hayat)
* **Canonical Scholar Name:** `حجت الاسلام دکتر زنجیرزن حسینی` (Must ALWAYS be used consistently across all Persian headers, footers, metadata, and cards).
* **Aesthetic Direction:** *"EduMe Warm Minimalism & Tonal Depth"* — Inspired by EduMe (Duetpixel) and `@whosajid` tonal layering: 3-layer warm alabaster surfaces (`#EFECE5` → `#F7F4EF` → `#FFFFFF`), natural top-edge highlight + soft warm drop-shadows instead of harsh 1px borders, `16px–20px` soft rounded cards, warm terracotta accents (`#B85D36`), and honey-amber highlights (`#D49A4E`).

## 2. Strict Color & Surface Tokens

### Light Mode (Warm Terracotta & Alabaster — Default)
* **Page Canvas Background (`--bg`):** `bg-[#F7F4EF]` (Warm Alabaster Paper).
* **Recessed Stage / Inset (`--bg-dark`):** `bg-[#EFECE5]` (Oatmeal / Linen for inputs, tab lists, and recessed containers).
* **Elevated Card / Surface (`--bg-light`):** `bg-white` (`#FFFFFF`) with top-edge highlight and soft warm diffuse shadow (avoiding harsh borders).
* **Primary Ink (`--text`):** `text-[#1F1A17]` (Deep Espresso Ink).
* **Secondary Body Copy (`--text-muted`):** `text-[#6E655F]` (Warm Clay).
* **Subtle Hairline Divider (when needed):** `border-[#E6DFD5]`.

### Dark Mode (Obsidian Scholarly Night)
* **Page Canvas Background:** `dark:bg-[#11100E]`.
* **Elevated Card / Surface:** `dark:bg-[#181614]`.
* **Muted / Secondary Surface:** `dark:bg-[#211E1B]`.
* **Primary Ink:** `dark:text-[#FAF7F2]`.
* **Secondary Body Copy:** `dark:text-[#A89F96]`.
* **1px Hairline Border:** `dark:border-[#2A2622]`.

### Brand Accents & Contrast Rules (WCAG AAA)
* **Primary Brand Accent (Warm Terracotta):** `#B85D36` (Hover state: `#9E4B28`, Soft active tint: `#FBF0EB`). Dark mode: `#E08A63` (Hover: `#EA9B76`).
* **Secondary Brand Accent (Honey Amber):** `#D49A4E` (Light highlight on dark backgrounds: `#E8B874`).
* **High-Contrast Floating Pill (Price / DRM Badge):** `bg-[#1F1A17]/90 text-[#F7F4EF] dark:bg-[#FAF7F2]/95 dark:text-[#1F1A17]`.
* **Anti-Slop Color Ban:** NEVER use neon cyan, purple/indigo gradients, bright lime, or default uncalibrated Tailwind `blue-500` / `red-500` / `green-500` buttons.

## 3. Typography & Trilingual Rules (`fa`, `ar`, `en`)
* **Persian & Arabic Font Stack:** `'Dana'`, `'Vazirmatn'`, sans-serif.
* **Zero Letter-Spacing Rule for RTL:** `letter-spacing: normal !important` on all RTL elements. NEVER apply `tracking-widest` or `tracking-wider` to Persian or Arabic text because it disconnects cursive letters.
* **English (LTR) Font Stack:** `'Inter'`, `-apple-system`, `BlinkMacSystemFont`, sans-serif.
* **Tabular Numerals:** Always use `.font-num` (`font-variant-numeric: tabular-nums`) and pass numbers through `toLocale(value)` from `useLanguage()`.
* **Heading Scale Discipline:**
  * Page `H1`: `text-xl sm:text-2xl font-bold leading-snug` (Capped at `text-2xl` — never use oversized `text-5xl` marketing headers).
  * Section `H2`: `text-lg sm:text-xl font-bold`.
  * Card Title `H3`: `text-base font-bold leading-snug line-clamp-2 min-h-[2.75rem]`.
  * Body Text: `text-xs sm:text-sm leading-relaxed text-justify`.
  * Archival Serial Tag: `text-[11px] font-mono` (e.g., `[CRS-01]`, `[ ۰۱ ]`).

## 4. Layout, Geometry & Logical RTL/LTR Properties
* **Logical CSS Properties Only:**
  * Forbidden: `ml-*`, `mr-*`, `pl-*`, `pr-*`, `left-*`, `right-*`, `text-left`, `text-right`, `border-l-*`, `border-r-*`, `rounded-l-*`, `rounded-r-*`.
  * Mandatory: `ms-*`, `me-*`, `ps-*`, `pe-*`, `start-*`, `end-*`, `text-start`, `text-end`, `border-s-*`, `border-e-*`, `rounded-s-*`, `rounded-e-*`.
* **Directional Icons:** All directional icons (`ArrowLeft`, `ArrowRight`, `ChevronLeft`, `ChevronRight`, `Send`) MUST include `rtl:rotate-0 ltr:rotate-180` (or appropriate directional flip) so they point accurately in both RTL and LTR.
* **Card Symmetry:** Every card inside a grid (`grid-cols-1 md:grid-cols-2 lg:grid-cols-3`) MUST use `flex flex-col justify-between` with fixed-height clamped titles (`line-clamp-2 min-h-[2.75rem]`) so sibling cards have identical heights.

## 5. Motion Physics & Haptics
* **Editorial Spring:** `{ type: 'spring', stiffness: 420, damping: 34, mass: 0.75 }`.
* **Tactile Press Spring:** `{ type: 'spring', stiffness: 520, damping: 28, mass: 0.6 }` with `whileTap={{ scale: 0.96 }}`.
* **Forbidden Animations:** Never use `animate-ping`, `animate-bounce`, or slow `ease-in` transitions.
