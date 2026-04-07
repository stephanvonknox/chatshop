const { TOOLKIT_PROFILE } = require('./tenant-config');

module.exports = TOOLKIT_PROFILE === 'thanu'
  ? require('./programmatic-seo.thanu')
  : TOOLKIT_PROFILE === 'ecomom'
  ? require('./programmatic-seo.ecomom')
  : require('./programmatic-seo.generic');
