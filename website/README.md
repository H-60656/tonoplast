# Tonoplast Commercial Website

Static marketing front door and download/install hub for **Tonoplast** (`website/`), built with Astro + Tailwind CSS in the Tonoplast Forest palette. Separate from the MkDocs technical documentation (`docs/`).

## Local Development

```bash
cd website
npm install
npm run dev       # http://127.0.0.1:4321
npm run build     # Outputs static site to website/dist/
npm run preview   # Preview production bundle locally
```

## Deploying (Cloudflare Pages / Vercel / Custom Domain)

1. Point the static site provider build command to `npm run build` and output directory to `dist` with root directory `website`.
2. Optional environment variables at build time:
   - `SITE_URL`: canonical domain (e.g. `https://tonoplast.io`)
   - `BASE_PATH`: optional subpath if deployed under a repo subpath (defaults to `/`)
3. Update `website/src/config/site.ts` (`links.auditBooking`, release version, or verified pilot case study metrics) as new channels or pilot case studies go live.
