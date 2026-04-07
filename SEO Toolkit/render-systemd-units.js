require('./env');

const fs = require('fs');
const path = require('path');

const { renderSystemdUnits } = require('./systemd-unit-renderer');
const { SYSTEMD_OUTPUT_DIR } = require('./toolkit-paths');

function parseArg(argv, name, fallback = null) {
  const arg = argv.find((value) => value.startsWith(`--${name}=`));
  return arg ? arg.split('=').slice(1).join('=') : fallback;
}

function main() {
  const argv = process.argv.slice(2);
  const outputDir = path.resolve(parseArg(argv, 'output-dir', SYSTEMD_OUTPUT_DIR));
  const units = renderSystemdUnits({
    nginxLogPath: parseArg(argv, 'nginx-log-path'),
    nodeEnv: parseArg(argv, 'node-env'),
    serviceGroup: parseArg(argv, 'service-group'),
    servicePrefix: parseArg(argv, 'service-prefix'),
    serviceUser: parseArg(argv, 'service-user'),
    siteRoot: parseArg(argv, 'site-root'),
    toolkitRoot: parseArg(argv, 'toolkit-root'),
  });

  fs.mkdirSync(outputDir, { recursive: true });
  for (const [filename, content] of Object.entries(units)) {
    fs.writeFileSync(path.join(outputDir, filename), `${content}\n`, 'utf8');
  }

  console.log(`Rendered ${Object.keys(units).length} systemd unit files into ${outputDir}`);
}

main();
