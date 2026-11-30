import { defineConfig } from 'astro/config';

// Sitio 100 % estático para GitHub Pages: la salida queda en dist/.
// Si vive en https://usuario.github.io/mi-repo, el Builder define PUBLIC_SITE_URL=https://usuario.github.io y PUBLIC_BASE_PATH=/mi-repo;
// en la raíz (repositorio usuario.github.io o dominio propio) PUBLIC_BASE_PATH queda vacío.
export default defineConfig({
  output: 'static',
  site: process.env.PUBLIC_SITE_URL || undefined,
  base: process.env.PUBLIC_BASE_PATH || '/',
  trailingSlash: 'always', // GitHub Pages sirve /carpeta/index.html como /carpeta/
});
