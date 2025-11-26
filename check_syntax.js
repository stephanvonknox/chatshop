try {
    const fs = require('fs');
    const code = fs.readFileSync('/root/honey/static/js/admin-blog-integration.js', 'utf8');
    // Just parsing it to check for syntax errors
    new Function(code);
    console.log('Syntax OK');
} catch (e) {
    console.error('Syntax Error:', e.message);
}
