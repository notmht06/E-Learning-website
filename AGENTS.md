# Project Rules
- **Scholar Identity**: Always write **«حجت الاسلام دکتر زنجیرزن حسینی»** (never truncate).
- **Auth & Security**: No hardcoded credentials, demo passwords, or seeded admin accounts. Every new endpoint must declare its auth dependency explicitly. Signed DRM stream tokens (`/api/v1/stream/token`), bcrypt/argon2 passwords, Range requests, ACID transactions.
- **Backend & Data**: No fake/mock data in production paths. Never swallow exceptions (`except: pass` / `.catch(() => {})`). Money, enrollments, and sessions live in Postgres/Redis, never in module globals. Async SQLAlchemy ORM only (no raw SQL), `AppException`.
- **Frontend & Design (`DESIGN.md`)**: Ban `blur-3xl`/neon glows, `bg-clip-text text-transparent`, `animate-pulse` badges, generic 3-col icon-box grids. Require `DanaFaNum`, 1px borders, obsidian `#0C0D0E` / warm paper `#FAF8F5` / copper `#8A532B`–`#C58B43`. UI strings go through `locales/*`, never inline in JSX.
- **Sync & SEO (`SEO_STANDARDS.md`)**: Any new Pydantic response field must be added to the frontend type in the same commit. Dynamic `sitemap.xml`, `robots.txt`, `llms.txt`, JSON-LD (`Course`, `Person`, `AudioObject`).
- **Persian Writing**: Ban «می‌باشد/می‌باشند» (use «است/هستند»), «می‌گردد/گردید» (use «می‌شود/شد»), AI clichés. Enforce ZWNJ (نیم‌فاصله), Persian digits (۰-۹), «گیومه», Persian ی/ک, scholarly tone.
- **Workflow**: Do not modify `alembic/versions/` or design-system colors without explicit request. One task per commit. Run `python -m pytest backend/tests -q` and `npx tsc --noEmit` before every commit.
