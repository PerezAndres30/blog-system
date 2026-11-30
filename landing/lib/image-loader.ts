/**
 * Cargador de imágenes para un sitio estático en GitHub Pages.
 * - Sin servidor no hay optimizador: la imagen se sirve tal cual.
 * - Si el sitio vive bajo una ruta (https://usuario.github.io/mi-repo), `next/image` NO le antepone esa ruta a las
 *   imágenes locales con `unoptimized`, así que este cargador lo hace (basePath viene de NEXT_PUBLIC_BASE_PATH).
 * - Las URL https:// remotas (p. ej. puestas desde el CMS) se dejan intactas.
 */
export default function imageLoader({ src, width }: { src: string; width: number; quality?: number }): string {
  if (/^https?:\/\//i.test(src)) return src;
  const base = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
  return `${base}${src}?w=${width}`;
}
