require('./env');

const path = require('path');
const { ensureSiteRootScaffold } = require('./site-scaffold');

function parseArg(argv, name, fallback = null) {
  const arg = argv.find((value) => value.startsWith(`--${name}=`));
  return arg ? arg.split('=').slice(1).join('=') : fallback;
}

async function main() {
  const argv = process.argv.slice(2);
  const siteRoot = parseArg(argv, 'site-root');
  const templateRoot = parseArg(argv, 'template-root');
  const overwrite = argv.includes('--overwrite');

  const result = ensureSiteRootScaffold({
    overwrite,
    siteRoot: siteRoot ? path.resolve(siteRoot) : undefined,
    templateRoot: templateRoot ? path.resolve(templateRoot) : undefined,
  });

  console.log(`Seeded site scaffold into ${result.siteRoot}`);
  console.log(`Scaffold source: ${result.scaffoldSource}`);
  console.log(`Template root: ${result.templateRoot || 'generated starter'}`);
  console.log(`Files copied: ${result.copiedFiles.length}`);
}

main().catch((error) => {
  console.error(`Site scaffold seed failed: ${error.message}`);
  process.exit(1);
});
