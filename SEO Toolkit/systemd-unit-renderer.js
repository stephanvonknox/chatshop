const path = require('path');

const {
  API_SERVICE_UNIT,
  NGINX_LOG_PATH,
  NODE_ENV,
  SERVICE_GROUP,
  SERVICE_PREFIX,
  SERVICE_USER,
  SITE_ROOT,
  TOOLKIT_ROOT,
} = require('./toolkit-paths');

function mergeOptions(options = {}) {
  return {
    nginxLogPath: options.nginxLogPath || NGINX_LOG_PATH,
    nodeEnv: options.nodeEnv || NODE_ENV,
    apiServiceUnit: options.apiServiceUnit || API_SERVICE_UNIT,
    serviceGroup: options.serviceGroup || SERVICE_GROUP,
    servicePrefix: options.servicePrefix || SERVICE_PREFIX,
    serviceUser: options.serviceUser || SERVICE_USER,
    siteRoot: path.resolve(options.siteRoot || SITE_ROOT),
    toolkitRoot: path.resolve(options.toolkitRoot || TOOLKIT_ROOT),
  };
}

function quoteUnitValue(value) {
  return `"${String(value).replace(/\\/g, '\\\\').replace(/"/g, '\\"')}"`;
}

function renderServiceUnit({
  after = ['network.target'],
  description,
  execStart,
  apiServiceUnit,
  nodeEnv,
  readWritePaths = [],
  requireApi = false,
  serviceGroup,
  servicePrefix,
  serviceUser,
  siteRoot,
  toolkitRoot,
  type = 'oneshot',
}) {
  const apiServiceName = apiServiceUnit || `${servicePrefix}.service`;
  const afterUnits = requireApi ? after.concat(apiServiceName) : after;
  const readWriteValue = Array.from(new Set([toolkitRoot, siteRoot, ...readWritePaths]))
    .map((value) => value.replace(/\s/g, '\\ '))
    .join(' ');
  const toolkitIsUnderHome = toolkitRoot === '/root'
    || toolkitRoot.startsWith('/root/')
    || toolkitRoot.startsWith('/home/')
    || toolkitRoot.startsWith('/run/user/');

  return [
    '[Unit]',
    `Description=${description}`,
    `After=${afterUnits.join(' ')}`,
    requireApi ? `Requires=${apiServiceName}` : null,
    '',
    '[Service]',
    `Type=${type}`,
    `User=${serviceUser}`,
    `Group=${serviceGroup}`,
    `WorkingDirectory=${toolkitRoot}`,
    `EnvironmentFile=${path.join(toolkitRoot, '.env')}`,
    `Environment=NODE_ENV=${nodeEnv}`,
    `Environment=${quoteUnitValue(`SITE_ROOT=${siteRoot}`)}`,
    `ExecStart=${execStart}`,
    'NoNewPrivileges=true',
    'PrivateTmp=true',
    `ProtectSystem=${toolkitIsUnderHome ? 'false' : 'full'}`,
    `ProtectHome=${toolkitIsUnderHome ? 'false' : 'true'}`,
    toolkitIsUnderHome ? null : `ReadWritePaths=${readWriteValue}`,
    '',
    '[Install]',
    type === 'simple' ? 'WantedBy=multi-user.target' : 'WantedBy=multi-user.target',
    '',
  ].filter(Boolean).join('\n');
}

function renderTimerUnit(description, onCalendar, unitName) {
  return [
    '[Unit]',
    `Description=${description}`,
    '',
    '[Timer]',
    `OnCalendar=${onCalendar}`,
    'Persistent=true',
    `Unit=${unitName}`,
    '',
    '[Install]',
    'WantedBy=timers.target',
    '',
  ].join('\n');
}

function renderSystemdUnits(options = {}) {
  const resolved = mergeOptions(options);

  const units = {};
  const apiServiceName = `${resolved.servicePrefix}-blog-api.service`;
  const autoGeneratorServiceName = `${resolved.servicePrefix}-auto-article-generator.service`;
  const backlogAutopublisherServiceName = `${resolved.servicePrefix}-article-backlog-autopublisher.service`;
  const seoMaintenanceServiceName = `${resolved.servicePrefix}-seo-maintenance.service`;
  const searchConsoleSyncServiceName = `${resolved.servicePrefix}-search-console-sync.service`;

  units[apiServiceName] = renderServiceUnit({
    description: 'SEO Toolkit Blog API (Node/Express)',
    execStart: '/usr/bin/env node server.js',
    apiServiceUnit: resolved.apiServiceUnit,
    nodeEnv: resolved.nodeEnv,
    serviceGroup: resolved.serviceGroup,
    servicePrefix: resolved.servicePrefix,
    serviceUser: resolved.serviceUser,
    siteRoot: resolved.siteRoot,
    toolkitRoot: resolved.toolkitRoot,
    type: 'simple',
  });

  units[autoGeneratorServiceName] = renderServiceUnit({
    description: 'SEO Toolkit Weekly Automatic Article Generator',
    execStart: '/usr/bin/env bash run-auto-article-generator.sh',
    apiServiceUnit: resolved.apiServiceUnit,
    nodeEnv: resolved.nodeEnv,
    serviceGroup: resolved.serviceGroup,
    servicePrefix: resolved.servicePrefix,
    serviceUser: resolved.serviceUser,
    siteRoot: resolved.siteRoot,
    toolkitRoot: resolved.toolkitRoot,
  });

  units[`${resolved.servicePrefix}-auto-article-generator.timer`] = renderTimerUnit(
    'Run SEO Toolkit automatic article generator weekly',
    'Mon *-*-* 04:10:00 UTC',
    autoGeneratorServiceName
  );

  units[backlogAutopublisherServiceName] = renderServiceUnit({
    description: 'SEO Toolkit Scheduled Backlog Article Publisher',
    execStart: '/usr/bin/env node auto-publish-article-backlog.js',
    apiServiceUnit: resolved.apiServiceUnit,
    nodeEnv: resolved.nodeEnv,
    requireApi: true,
    serviceGroup: resolved.serviceGroup,
    servicePrefix: resolved.servicePrefix,
    serviceUser: resolved.serviceUser,
    siteRoot: resolved.siteRoot,
    toolkitRoot: resolved.toolkitRoot,
  });

  units[`${resolved.servicePrefix}-article-backlog-autopublisher.timer`] = renderTimerUnit(
    'Run SEO Toolkit backlog article autopublisher every 10 minutes',
    '*-*-* *:00/10:00',
    backlogAutopublisherServiceName
  );

  units[seoMaintenanceServiceName] = renderServiceUnit({
    description: 'SEO Toolkit maintenance pipeline',
    execStart: '/usr/bin/env node run-seo-maintenance.js',
    apiServiceUnit: resolved.apiServiceUnit,
    nodeEnv: resolved.nodeEnv,
    readWritePaths: resolved.nginxLogPath ? [path.dirname(resolved.nginxLogPath)] : [],
    requireApi: true,
    serviceGroup: resolved.serviceGroup,
    servicePrefix: resolved.servicePrefix,
    serviceUser: resolved.serviceUser,
    siteRoot: resolved.siteRoot,
    toolkitRoot: resolved.toolkitRoot,
  });

  units[`${resolved.servicePrefix}-seo-maintenance.timer`] = renderTimerUnit(
    'Daily SEO Toolkit SEO maintenance',
    '*-*-* 02:35:00 UTC',
    seoMaintenanceServiceName
  );

  units[searchConsoleSyncServiceName] = renderServiceUnit({
    description: 'SEO Toolkit Search Console Metrics Sync',
    execStart: '/usr/bin/env bash run-search-console-sync.sh',
    apiServiceUnit: resolved.apiServiceUnit,
    nodeEnv: resolved.nodeEnv,
    serviceGroup: resolved.serviceGroup,
    servicePrefix: resolved.servicePrefix,
    serviceUser: resolved.serviceUser,
    siteRoot: resolved.siteRoot,
    toolkitRoot: resolved.toolkitRoot,
  });

  units[`${resolved.servicePrefix}-search-console-sync.timer`] = renderTimerUnit(
    'Run SEO Toolkit Search Console sync daily',
    '*-*-* 03:20:00 UTC',
    searchConsoleSyncServiceName
  );

  const blogSyncServiceName = `${resolved.servicePrefix}-blog-sync.service`;

  units[blogSyncServiceName] = renderServiceUnit({
    description: 'SEO Toolkit Host Blog Sync (Flask API adapter)',
    execStart: '/usr/bin/env node sync-host-blog.js',
    apiServiceUnit: resolved.apiServiceUnit,
    nodeEnv: resolved.nodeEnv,
    serviceGroup: resolved.serviceGroup,
    servicePrefix: resolved.servicePrefix,
    serviceUser: resolved.serviceUser,
    siteRoot: resolved.siteRoot,
    toolkitRoot: resolved.toolkitRoot,
  });

  units[`${resolved.servicePrefix}-blog-sync.timer`] = renderTimerUnit(
    'Run SEO Toolkit host blog sync every 30 minutes',
    '*-*-* *:00/30:00',
    blogSyncServiceName
  );

  return units;
}

module.exports = {
  renderSystemdUnits,
};
