const fs = require('fs');
const path = require('path');

const {
  SITE_ROOT,
  TOOLKIT_ROOT,
} = require('./toolkit-paths');
const { buildStarterSiteFiles } = require('./starter-site');

function copyRecursive(sourcePath, targetPath, options, copiedFiles) {
  const sourceStats = fs.statSync(sourcePath);

  if (sourceStats.isDirectory()) {
    fs.mkdirSync(targetPath, { recursive: true });
    for (const entry of fs.readdirSync(sourcePath, { withFileTypes: true })) {
      copyRecursive(
        path.join(sourcePath, entry.name),
        path.join(targetPath, entry.name),
        options,
        copiedFiles
      );
    }
    return;
  }

  if (!options.overwrite && fs.existsSync(targetPath)) {
    return;
  }

  fs.mkdirSync(path.dirname(targetPath), { recursive: true });
  fs.copyFileSync(sourcePath, targetPath);
  copiedFiles.push(targetPath);
}

function ensureSiteRootScaffold(options = {}) {
  const siteRoot = path.resolve(options.siteRoot || SITE_ROOT);
  const templateRoot = options.templateRoot ? path.resolve(options.templateRoot) : null;
  const overwrite = options.overwrite === true;
  const copiedFiles = [];

  fs.mkdirSync(siteRoot, { recursive: true });

  if (templateRoot && fs.existsSync(templateRoot) && fs.statSync(templateRoot).isDirectory()) {
    copyRecursive(templateRoot, siteRoot, { overwrite }, copiedFiles);
  }

  if (!templateRoot) {
    // The default portable scaffold is generated from toolkit config so a fresh
    // repo does not inherit another tenant's static HTML by accident.
    for (const [relativePath, content] of Object.entries(buildStarterSiteFiles())) {
      const targetPath = path.join(siteRoot, relativePath);
      if (!overwrite && fs.existsSync(targetPath)) {
        continue;
      }

      fs.mkdirSync(path.dirname(targetPath), { recursive: true });
      fs.writeFileSync(targetPath, content, 'utf8');
      copiedFiles.push(targetPath);
    }
  }

  const sharedPolicySource = path.join(TOOLKIT_ROOT, 'shared', 'seo-title-policy.js');
  const sharedPolicyTarget = path.join(siteRoot, 'shared', 'seo-title-policy.js');
  if (fs.existsSync(sharedPolicySource) && (overwrite || !fs.existsSync(sharedPolicyTarget))) {
    fs.mkdirSync(path.dirname(sharedPolicyTarget), { recursive: true });
    fs.copyFileSync(sharedPolicySource, sharedPolicyTarget);
    copiedFiles.push(sharedPolicyTarget);
  }

  return {
    copiedFiles,
    siteRoot,
    scaffoldSource: templateRoot ? 'template-root' : 'generated-starter',
    templateRoot: templateRoot || null,
  };
}

module.exports = {
  ensureSiteRootScaffold,
};
