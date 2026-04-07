const { spawn } = require('child_process');

const commands = [
  ['node', ['preflight.js']],
  ['node', ['import-nginx-seo-log.js']],
  ['node', ['sync-search-console.js']],
  ['node', ['sync-article-images.js']],
  ['node', ['seo-growth-loop.js']],
  ['node', ['preflight.js']],
  ['node', ['aeo-audit.js']],
  ['node', ['geo-audit.js']],
  ['node', ['ping-sitemaps.js']],
  ['node', ['audit-pagespeed.js']],
];

async function runCommand(command, args) {
  await new Promise((resolve, reject) => {
    const child = spawn(command, args, { stdio: 'inherit', cwd: __dirname });
    child.on('exit', (code) => {
      if (code === 0) {
        resolve();
      } else {
        reject(new Error(`${command} ${args.join(' ')} exited with code ${code}`));
      }
    });
    child.on('error', reject);
  });
}

(async () => {
  for (const [command, args] of commands) {
    await runCommand(command, args);
  }
})().catch((error) => {
  console.error(`SEO maintenance failed: ${error.message}`);
  process.exit(1);
});
