#!/usr/bin/env node
'use strict';

/**
 * sync-host-blog.js — API-based blog sync adapter
 *
 * Pulls blog posts from the host Flask backend (ecomom.in) at
 * GET http://127.0.0.1:5000/api/blog/posts and upserts them into
 * the SEO Toolkit PostgreSQL database.
 *
 * The host blog in Flask/SQLite remains the single source of truth.
 * This adapter is read-only — it never writes back to the host.
 */

require('./env');
const { Pool } = require('pg');
const http = require('http');
const https = require('https');

const HOST_BLOG_API = process.env.ECOMOM_HOST_BLOG_API || 'http://127.0.0.1:5000/api/blog/posts';

function fetchJson(url) {
  return new Promise((resolve, reject) => {
    const client = url.startsWith('https') ? https : http;
    const req = client.get(url, { timeout: 15000 }, (res) => {
      if (res.statusCode < 200 || res.statusCode >= 300) {
        return reject(new Error(`HTTP ${res.statusCode} from ${url}`));
      }
      const chunks = [];
      res.on('data', (c) => chunks.push(c));
      res.on('end', () => {
        try {
          resolve(JSON.parse(Buffer.concat(chunks).toString()));
        } catch (err) {
          reject(new Error(`Invalid JSON from ${url}: ${err.message}`));
        }
      });
    });
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error(`Timeout fetching ${url}`)); });
  });
}

function mapHostPost(post) {
  const category = Array.isArray(post.tags) && post.tags.length > 0
    ? post.tags[0]
    : (post.category || 'General');

  let excerpt = post.excerpt || '';
  // The toolkit DB enforces a 110-char minimum excerpt for meta-description quality.
  // If the host excerpt is too short, extend it from the content body.
  if (excerpt.length < 110 && post.content) {
    const stripped = post.content.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
    excerpt = stripped.slice(0, 200);
  }
  if (excerpt.length < 110) {
    excerpt = (excerpt + ' — ' + (post.title || 'Untitled')).padEnd(110, '.');
  }

  return {
    title: post.title || 'Untitled',
    seo_title: post.meta_title || null,
    excerpt,
    category,
    published_date: post.published_at || post.created_at || new Date().toISOString(),
    author: post.author || 'Ecomom Team',
    image: post.featured_image || null,
    content: post.content || '',
    slug: post.slug,
  };
}

async function syncHostBlog() {
  const pool = new Pool({ connectionString: process.env.DATABASE_URL });

  try {
    console.log(`[sync-host-blog] Fetching posts from ${HOST_BLOG_API}`);
    const response = await fetchJson(HOST_BLOG_API);

    // The Flask API may return { posts: [...] } or an array directly
    const posts = Array.isArray(response) ? response : (response.posts || response.data || []);

    if (!Array.isArray(posts) || posts.length === 0) {
      console.log('[sync-host-blog] No posts returned from host API. Nothing to sync.');
      await pool.end();
      return;
    }

    console.log(`[sync-host-blog] Received ${posts.length} post(s) from host.`);

    let inserted = 0;
    let updated = 0;
    let unchanged = 0;

    for (const raw of posts) {
      if (!raw.slug) {
        console.warn(`[sync-host-blog] Skipping post without slug: "${raw.title}"`);
        continue;
      }

      const p = mapHostPost(raw);

      const result = await pool.query(
        `INSERT INTO blog_posts (title, seo_title, excerpt, category, published_date, author, image, content, slug)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
         ON CONFLICT (slug) DO UPDATE SET
           title      = EXCLUDED.title,
           excerpt    = EXCLUDED.excerpt,
           category   = EXCLUDED.category,
           published_date = EXCLUDED.published_date,
           author     = EXCLUDED.author,
           image      = EXCLUDED.image,
           content    = EXCLUDED.content,
           updated_at = NOW()
         WHERE blog_posts.title      IS DISTINCT FROM EXCLUDED.title
            OR blog_posts.excerpt    IS DISTINCT FROM EXCLUDED.excerpt
            OR blog_posts.content    IS DISTINCT FROM EXCLUDED.content
            OR blog_posts.image      IS DISTINCT FROM EXCLUDED.image
         RETURNING (xmax = 0) AS is_insert`,
        [p.title, p.seo_title, p.excerpt, p.category, p.published_date, p.author, p.image, p.content, p.slug]
      );

      if (result.rowCount === 0) {
        unchanged++;
      } else if (result.rows[0].is_insert) {
        inserted++;
      } else {
        updated++;
      }
    }

    console.log(`[sync-host-blog] Sync complete: ${inserted} inserted, ${updated} updated, ${unchanged} unchanged.`);
    await pool.end();
  } catch (err) {
    console.error(`[sync-host-blog] ERROR: ${err.message}`);
    await pool.end();
    process.exitCode = 1;
  }
}

syncHostBlog();
