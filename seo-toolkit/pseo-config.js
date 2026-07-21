const { TOOLKIT_PROFILE } = require('./tenant-config');

module.exports = TOOLKIT_PROFILE === 'thanu'
  ? require('./pseo-config.thanu')
  : TOOLKIT_PROFILE === 'ecomom'
  ? require('./pseo-config.ecomom')
  : require('./pseo-config.generic');
