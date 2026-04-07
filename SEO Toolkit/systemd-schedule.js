const fs = require('fs');
const { execFile } = require('child_process');
const { promisify } = require('util');

const execFileAsync = promisify(execFile);

const { SERVICE_PREFIX } = require('./toolkit-paths');

function buildTimerDefinitions(prefix) {
  const p = prefix || SERVICE_PREFIX;
  return {
    maintenance: {
      id: 'maintenance',
      label: 'SEO maintenance',
      description: 'Rebuilds, validates, imports crawl logs, and runs audits.',
      timerUnit: `${p}-seo-maintenance.timer`,
      serviceUnit: `${p}-seo-maintenance.service`,
      timerPath: `/etc/systemd/system/${p}-seo-maintenance.timer`,
    },
    visibilitySync: {
      id: 'visibilitySync',
      label: 'Visibility metrics sync',
      description: 'Refreshes Search Console data or the autonomous observability fallback.',
      timerUnit: `${p}-search-console-sync.timer`,
      serviceUnit: `${p}-search-console-sync.service`,
      timerPath: `/etc/systemd/system/${p}-search-console-sync.timer`,
    },
    articleAutopublish: {
      id: 'articleAutopublish',
      label: 'Article backlog autopublisher',
      description: 'Publishes approved backlog articles on the recurring cadence.',
      timerUnit: `${p}-article-backlog-autopublisher.timer`,
      serviceUnit: `${p}-article-backlog-autopublisher.service`,
      timerPath: `/etc/systemd/system/${p}-article-backlog-autopublisher.timer`,
    },
    autoArticleGeneration: {
      id: 'autoArticleGeneration',
      label: 'Automatic article generation',
      description: 'Generates new backlog content on the weekly automation window.',
      timerUnit: `${p}-auto-article-generator.timer`,
      serviceUnit: `${p}-auto-article-generator.service`,
      timerPath: `/etc/systemd/system/${p}-auto-article-generator.timer`,
    },
  };
}

const TIMER_DEFINITIONS = buildTimerDefinitions();

function parsePropertyBlock(output = '') {
  return String(output)
    .split('\n')
    .filter(Boolean)
    .reduce((accumulator, line) => {
      const separatorIndex = line.indexOf('=');
      if (separatorIndex === -1) {
        return accumulator;
      }

      const key = line.slice(0, separatorIndex).trim();
      const value = line.slice(separatorIndex + 1).trim();
      accumulator[key] = value;
      return accumulator;
    }, {});
}

function parseTimerFile(fileContents = '') {
  const onCalendarMatch = String(fileContents).match(/^OnCalendar=(.+)$/m);
  return {
    onCalendar: onCalendarMatch ? onCalendarMatch[1].trim() : '',
  };
}

function normalizeSystemdTimestamp(value) {
  const normalized = String(value || '').trim();
  if (!normalized || normalized === 'n/a') {
    return null;
  }

  const timestamp = new Date(
    normalized
      .replace(/^[A-Za-z]{3}\s+/, '')
      .replace(/\s+([A-Z]{2,5})$/, '')
  );
  return Number.isNaN(timestamp.getTime()) ? null : timestamp.toISOString();
}

function humanizeOnCalendar(value = '') {
  const normalized = String(value || '').trim();
  if (!normalized) {
    return 'Schedule unavailable';
  }

  if (normalized === '*-*-* 02:35:00 UTC') {
    return 'Daily at 02:35 UTC';
  }
  if (normalized === '*-*-* 03:20:00 UTC') {
    return 'Daily at 03:20 UTC';
  }
  if (normalized === '*-*-* *:00/10:00') {
    return 'Every 10 minutes';
  }
  if (normalized === 'Mon *-*-* 04:10:00 UTC') {
    return 'Every Monday at 04:10 UTC';
  }

  return normalized;
}

async function readSystemdTimer(timerDefinition, options = {}) {
  const execFn = options.execFile || execFileAsync;
  const readFile = options.readFile || fs.promises.readFile;
  const definition = typeof timerDefinition === 'string'
    ? TIMER_DEFINITIONS[timerDefinition]
    : timerDefinition;

  if (!definition) {
    throw new Error(`Unknown timer definition: ${timerDefinition}`);
  }

  let onCalendar = '';
  try {
    const timerFile = await readFile(definition.timerPath, 'utf8');
    onCalendar = parseTimerFile(timerFile).onCalendar;
  } catch (_error) {
    onCalendar = '';
  }

  try {
    const { stdout } = await execFn('systemctl', [
      'show',
      definition.timerUnit,
      '--property=Id,Description,Unit,NextElapseUSecRealtime,LastTriggerUSec,ActiveState,SubState,Result,LoadState,UnitFileState',
    ]);
    const properties = parsePropertyBlock(stdout);
    const timerInstalled = fs.existsSync(definition.timerPath);
    const nextRunAt = normalizeSystemdTimestamp(properties.NextElapseUSecRealtime);
    const lastRunAt = normalizeSystemdTimestamp(properties.LastTriggerUSec);
    const verified = Boolean(
      timerInstalled
      && properties.LoadState === 'loaded'
      && properties.ActiveState === 'active'
      && properties.UnitFileState !== 'disabled'
      && onCalendar
      && (nextRunAt || lastRunAt)
    );

    return {
      id: definition.id,
      label: definition.label,
      description: properties.Description || definition.description,
      timerUnit: properties.Id || definition.timerUnit,
      serviceUnit: properties.Unit || definition.serviceUnit,
      onCalendar,
      onCalendarDisplay: humanizeOnCalendar(onCalendar),
      lastRunAt,
      nextRunAt,
      activeState: properties.ActiveState || 'unknown',
      subState: properties.SubState || 'unknown',
      result: properties.Result || null,
      verified,
    };
  } catch (error) {
    return {
      id: definition.id,
      label: definition.label,
      description: definition.description,
      timerUnit: definition.timerUnit,
      serviceUnit: definition.serviceUnit,
      onCalendar,
      onCalendarDisplay: humanizeOnCalendar(onCalendar),
      lastRunAt: null,
      nextRunAt: null,
      activeState: 'unknown',
      subState: 'unknown',
      result: null,
      verified: false,
      error: error.message,
    };
  }
}

async function getAutomationSchedules(keys = Object.keys(TIMER_DEFINITIONS), options = {}) {
  const selectedKeys = Array.isArray(keys) ? keys : [keys];
  const schedules = await Promise.all(selectedKeys.map((key) => readSystemdTimer(key, options)));
  return schedules.reduce((accumulator, schedule) => {
    accumulator[schedule.id] = schedule;
    return accumulator;
  }, {});
}

module.exports = {
  TIMER_DEFINITIONS,
  buildTimerDefinitions,
  getAutomationSchedules,
  humanizeOnCalendar,
  normalizeSystemdTimestamp,
  parsePropertyBlock,
  parseTimerFile,
  readSystemdTimer,
};
