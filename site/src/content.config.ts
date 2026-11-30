import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

// Los .md de src/content/posts/ los escribe el Builder (API de Orquestación) a partir de los posts publicados del CMS.
// El front matter es el que genera SiteWriter: post_id, title, slug, date, updated, excerpt, cover, categories, tags.
const posts = defineCollection({
  loader: glob({ pattern: '*.md', base: './src/content/posts' }),
  schema: z.object({
    post_id: z.number(),
    title: z.string(),
    slug: z.string(),
    excerpt: z.string().default(''),
    cover: z.string().nullable().optional(),
    date: z.coerce.date(),
    updated: z.coerce.date().optional(),
    categories: z.array(z.string()).default([]),
    tags: z.array(z.string()).default([]),
  }),
});

export const collections = { posts };
