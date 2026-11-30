import type { NextConfig } from "next";

// Landing 100 % estática para GitHub Pages: `next build` genera la carpeta `out/`.
// Si el sitio vive en https://usuario.github.io/mi-repo (repositorio de proyecto), el Builder define NEXT_PUBLIC_BASE_PATH=/mi-repo;
// si vive en la raíz (repositorio usuario.github.io o dominio propio) queda vacío.
const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

const nextConfig: NextConfig = {
  output: "export",
  basePath,
  trailingSlash: true, // GitHub Pages sirve /carpeta/index.html como /carpeta/
  reactStrictMode: true,
  // Sin servidor no hay optimizador de imágenes: se sirven tal cual (también permite imágenes https:// de cualquier dominio y SVG).
  // El cargador propio antepone el basePath a las imágenes locales (ver lib/image-loader.ts).
  images: { loader: "custom", loaderFile: "./lib/image-loader.ts" },
  // Permite abrir `npm run dev` desde otra IP de tu red (p. ej. http://192.168.56.1:3000).
  allowedDevOrigins: ["192.168.56.1", "192.168.*.*", "10.*.*.*", "172.16.*.*", "*.local"],
};

export default nextConfig;
