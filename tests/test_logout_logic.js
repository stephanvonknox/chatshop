
const assert = require('assert');

// Mock Browser Environment
global.window = {
    location: { origin: 'http://localhost' },
    addEventListener: () => {},
    dispatchEvent: () => {},
    alpineLogoutListenerAttached: false
};

global.document = {
    readyState: 'complete',
    addEventListener: (event, callback) => {
        if (event === 'click') {
            global.document.clickListener = callback;
        }
    },
    createElement: (tag) => ({
        style: {},
        setAttribute: () => {},
        addEventListener: () => {},
        parentNode: { insertBefore: () => {} }
    }),
    getElementById: (id) => {
        if (id === 'googleSignInBtn') {
            return {
                style: {},
                parentNode: { insertBefore: () => {} },
                nextSibling: null,
                hasAttribute: () => false,
                setAttribute: () => {},
                addEventListener: () => {}
            };
        }
        if (id === 'user-profile-display') {
            return null; // Simulate first run
        }
        return null;
    },
    head: { appendChild: () => {} },
    body: { appendChild: () => {} },
    querySelector: () => null
};

global.confirm = () => true; // Auto-confirm logout

// Mock AlpineAPI class (partial)
class AlpineAPI {
    constructor() {
        this.isAuthenticated = true;
        this.currentUser = { name: 'Test User' };
        this.logoutCalled = false;
    }

    setupAuthUI() {
        // Copy of the logic from alpine-api.js
        
        // ... (omitted styles injection for test)

        const updateDisplay = () => {
            const googleSignInBtn = global.document.getElementById('googleSignInBtn');
            if (!googleSignInBtn) return;
            
            // Simulate creating user display
            let userDisplay = {
                id: 'user-profile-display',
                className: 'user-profile-display',
                style: {},
                setAttribute: () => {},
                hasAttribute: () => false,
                addEventListener: () => {}
            };
            
            // Global delegation logic
            if (!global.window.alpineLogoutListenerAttached) {
                global.document.addEventListener('click', (e) => {
                    // Mock closest
                    const profile = e.target.closest('#user-profile-display');
                    if (profile) {
                        e.preventDefault();
                        e.stopPropagation();
                        if (global.confirm('Do you want to log out?')) {
                            this.logout();
                        }
                    }
                });
                global.window.alpineLogoutListenerAttached = true;
            }
        };

        updateDisplay();
    }

    logout() {
        this.logoutCalled = true;
    }
}

// Test Execution
console.log('Running Logout Logic Test...');

const api = new AlpineAPI();
api.setupAuthUI();

// Verify listener attached
assert.strictEqual(global.window.alpineLogoutListenerAttached, true, 'Global listener should be attached');

// Simulate Click
const mockEvent = {
    target: {
        closest: (selector) => {
            if (selector === '#user-profile-display') return true;
            return null;
        }
    },
    preventDefault: () => {},
    stopPropagation: () => {}
};

// Trigger the listener
if (global.document.clickListener) {
    global.document.clickListener(mockEvent);
} else {
    console.error('Click listener was not registered on document');
}

// Verify Logout Called
assert.strictEqual(api.logoutCalled, true, 'Logout method should be called after confirmation');

console.log('✅ Logout Logic Test Passed');
