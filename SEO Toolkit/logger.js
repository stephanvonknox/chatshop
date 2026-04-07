const LOG_LEVELS = { debug: 10, info: 20, warn: 30, error: 40 };

const CURRENT_LEVEL = LOG_LEVELS[
  String(process.env.SEO_TOOLKIT_LOG_LEVEL || 'info').toLowerCase()
] || LOG_LEVELS.info;

const JSON_OUTPUT = process.env.SEO_TOOLKIT_LOG_FORMAT === 'json';

function formatMessage(level, message, context) {
  if (JSON_OUTPUT) {
    const entry = {
      timestamp: new Date().toISOString(),
      level,
      message,
      ...context,
    };
    return JSON.stringify(entry);
  }

  const ts = new Date().toISOString();
  const prefix = `[${ts}] [${level.toUpperCase()}]`;

  if (context && Object.keys(context).length > 0) {
    const pairs = Object.entries(context)
      .map(([k, v]) => `${k}=${typeof v === 'string' ? v : JSON.stringify(v)}`)
      .join(' ');
    return `${prefix} ${message} ${pairs}`;
  }

  return `${prefix} ${message}`;
}

function log(level, message, context = {}) {
  if (LOG_LEVELS[level] < CURRENT_LEVEL) return;

  const formatted = formatMessage(level, message, context);

  if (level === 'error') {
    process.stderr.write(formatted + '\n');
  } else {
    process.stdout.write(formatted + '\n');
  }
}

module.exports = {
  debug: (msg, ctx) => log('debug', msg, ctx),
  info: (msg, ctx) => log('info', msg, ctx),
  warn: (msg, ctx) => log('warn', msg, ctx),
  error: (msg, ctx) => log('error', msg, ctx),
  child: (baseContext) => ({
    debug: (msg, ctx) => log('debug', msg, { ...baseContext, ...ctx }),
    info: (msg, ctx) => log('info', msg, { ...baseContext, ...ctx }),
    warn: (msg, ctx) => log('warn', msg, { ...baseContext, ...ctx }),
    error: (msg, ctx) => log('error', msg, { ...baseContext, ...ctx }),
  }),
};
