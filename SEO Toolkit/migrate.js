require('./env');

const fs = require('fs');
const path = require('path');
const { Pool } = require('pg');

const MIGRATIONS_DIR = path.join(__dirname, 'migrations');
const SCHEMA_PATH = path.join(__dirname, 'schema.sql');

async function ensureMigrationsTable(client) {
  await client.query(`
    CREATE TABLE IF NOT EXISTS seo_schema_migrations (
      id SERIAL PRIMARY KEY,
      filename TEXT NOT NULL UNIQUE,
      applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
  `);
}

async function getAppliedMigrations(client) {
  const { rows } = await client.query(
    'SELECT filename FROM seo_schema_migrations ORDER BY id ASC'
  );
  return new Set(rows.map((r) => r.filename));
}

function discoverMigrations() {
  if (!fs.existsSync(MIGRATIONS_DIR)) {
    return [];
  }
  return fs.readdirSync(MIGRATIONS_DIR)
    .filter((f) => f.endsWith('.sql'))
    .sort();
}

async function applyBaseSchema(client) {
  const schemaSql = fs.readFileSync(SCHEMA_PATH, 'utf8');
  await client.query(schemaSql);
  console.log('[migrate] Base schema applied (idempotent).');
}

async function runMigrations(options = {}) {
  const connectionString = options.connectionString || process.env.DATABASE_URL;
  if (!connectionString) {
    console.error('[migrate] DATABASE_URL is required.');
    process.exit(1);
  }

  const pool = new Pool({ connectionString });
  const client = await pool.connect();

  try {
    await applyBaseSchema(client);
    await ensureMigrationsTable(client);

    const applied = await getAppliedMigrations(client);
    const available = discoverMigrations();
    const pending = available.filter((f) => !applied.has(f));

    if (pending.length === 0) {
      console.log('[migrate] No pending migrations.');
      return { applied: 0 };
    }

    console.log(`[migrate] ${pending.length} pending migration(s).`);

    for (const filename of pending) {
      const sql = fs.readFileSync(path.join(MIGRATIONS_DIR, filename), 'utf8');

      await client.query('BEGIN');
      try {
        await client.query(sql);
        await client.query(
          'INSERT INTO seo_schema_migrations (filename) VALUES ($1)',
          [filename]
        );
        await client.query('COMMIT');
        console.log(`[migrate]  ✓ ${filename}`);
      } catch (error) {
        await client.query('ROLLBACK');
        console.error(`[migrate]  ✗ ${filename}: ${error.message}`);
        throw error;
      }
    }

    console.log(`[migrate] Done. ${pending.length} migration(s) applied.`);
    return { applied: pending.length };
  } finally {
    client.release();
    await pool.end();
  }
}

if (require.main === module) {
  runMigrations()
    .then((result) => {
      process.exit(result.applied >= 0 ? 0 : 1);
    })
    .catch((error) => {
      console.error(`[migrate] Fatal: ${error.message}`);
      process.exit(1);
    });
}

module.exports = { runMigrations };
