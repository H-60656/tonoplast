// @ts-check
import { defineConfig } from 'astro/config';
import tailwindcss from '@tailwindcss/vite';

const siteUrl = process.env.SITE_URL || undefined;
const basePath = process.env.BASE_PATH || '/';

export default defineConfig({
  ...(siteUrl ? { site: siteUrl } : {}),
  base: basePath,
  output: 'static',
  vite: {
    plugins: [tailwindcss()],
  },
});
