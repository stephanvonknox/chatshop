const path = require('path');
const { DEFAULT_NGINX_LOG_PATH } = require('./tenant-config');

const TOOLKIT_ROOT = path.resolve(__dirname);
const SITE_ROOT = process.env.SITE_ROOT
  ? path.resolve(process.env.SITE_ROOT)
  : path.join(TOOLKIT_ROOT, 'site-root');
const SITE_TEMPLATE_ROOT = process.env.SEO_TOOLKIT_SITE_TEMPLATE_ROOT
  ? path.resolve(process.env.SEO_TOOLKIT_SITE_TEMPLATE_ROOT)
  : path.join(TOOLKIT_ROOT, 'site-template');
const PUBLISH_ROOT = process.env.SEO_TOOLKIT_PUBLISH_ROOT
  ? path.resolve(process.env.SEO_TOOLKIT_PUBLISH_ROOT)
  : null;
const SYSTEMD_OUTPUT_DIR = process.env.SEO_TOOLKIT_SYSTEMD_OUTPUT_DIR
  ? path.resolve(process.env.SEO_TOOLKIT_SYSTEMD_OUTPUT_DIR)
  : path.join(TOOLKIT_ROOT, 'generated-systemd');
const GROWTH_RUNTIME_DIR = process.env.SEO_TOOLKIT_GROWTH_RUNTIME_DIR
  ? path.resolve(process.env.SEO_TOOLKIT_GROWTH_RUNTIME_DIR)
  : path.join(TOOLKIT_ROOT, 'generated-runtime');
const GROWTH_OVERRIDES_PATH = process.env.SEO_TOOLKIT_GROWTH_OVERRIDES_PATH
  ? path.resolve(process.env.SEO_TOOLKIT_GROWTH_OVERRIDES_PATH)
  : path.join(GROWTH_RUNTIME_DIR, 'seo-growth-overrides.json');
const SERVICE_PREFIX = String(process.env.SEO_TOOLKIT_SERVICE_PREFIX || 'seo-toolkit').trim() || 'seo-toolkit';
const SERVICE_USER = String(process.env.SEO_TOOLKIT_SERVICE_USER || 'www-data').trim() || 'www-data';
const SERVICE_GROUP = String(process.env.SEO_TOOLKIT_SERVICE_GROUP || SERVICE_USER).trim() || SERVICE_USER;
const NODE_ENV = String(process.env.NODE_ENV || 'production').trim() || 'production';
const NGINX_LOG_PATH = String(process.env.SEO_NGINX_LOG_PATH || DEFAULT_NGINX_LOG_PATH).trim();
const API_SERVICE_UNIT = String(process.env.SEO_TOOLKIT_API_SERVICE_UNIT || `${SERVICE_PREFIX}.service`).trim() || `${SERVICE_PREFIX}.service`;

module.exports = {
  API_SERVICE_UNIT,
  NGINX_LOG_PATH,
  NODE_ENV,
  PUBLISH_ROOT,
  GROWTH_OVERRIDES_PATH,
  GROWTH_RUNTIME_DIR,
  SERVICE_GROUP,
  SERVICE_PREFIX,
  SERVICE_USER,
  SITE_ROOT,
  SITE_TEMPLATE_ROOT,
  SYSTEMD_OUTPUT_DIR,
  TOOLKIT_ROOT,
};
