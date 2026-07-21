const { TOOLKIT_PROFILE } = require('./tenant-config');

module.exports = TOOLKIT_PROFILE === 'thanu'
  ? require('./automated-article-factory.thanu')
  : TOOLKIT_PROFILE === 'ecomom'
  ? require('./automated-article-factory.ecomom')
  : require('./automated-article-factory.generic');
