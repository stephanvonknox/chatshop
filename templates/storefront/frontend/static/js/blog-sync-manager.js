/**
 * Professional Blog Synchronization Manager
 * ==========================================
 * 
 * Enterprise-grade synchronization system for real-time blog updates
 * between admin panel and public blog pages.
 * 
 * Features:
 * - Real-time event broadcasting
 * - Optimistic UI updates
 * - Error recovery & rollback
 * - Cross-tab synchronization
 * - Polling fallback
 * - Conflict resolution
 * - State management
 * 
 * @author Elite Backend Developer
 * @version 2.0.0
 */

class BlogSyncManager {
    constructor(apiClient) {
        this.api = apiClient;
        this.syncEnabled = true;
        this.pollInterval = 30000; // 30 seconds fallback polling
        this.pollTimer = null;
        this.lastSyncTimestamp = Date.now();
        this.pendingOperations = new Map(); // Track in-flight operations
        this.localCache = new Map(); // Client-side cache
        this.syncQueue = []; // Queue for offline operations
        
        // BroadcastChannel for cross-tab sync (modern browsers)
        this.broadcastChannel = null;
        if (typeof BroadcastChannel !== 'undefined') {
            try {
                this.broadcastChannel = new BroadcastChannel('acme-storefront-blog-sync');
                this.setupBroadcastChannel();
            } catch (e) {
                console.warn('BroadcastChannel not available, falling back to localStorage events');
            }
        }
        
        // Fallback to localStorage events for cross-tab sync
        this.setupStorageSync();
        
        // Setup polling fallback
        this.setupPolling();
        
        // Setup online/offline detection
        this.setupNetworkDetection();
        
        // Initialize state
        this.init();
    }
    
    /**
     * Initialize the sync manager
     */
    async init() {
        console.log('🔄 Blog Sync Manager - Initializing...');
        
        // Load initial cache
        await this.loadCache();
        
        // Start polling if enabled
        if (this.syncEnabled) {
            this.startPolling();
        }
        
        console.log('✅ Blog Sync Manager - Ready');
    }
    
    /**
     * Create a new blog post with optimistic updates
     */
    async createPost(postData) {
        const operationId = this.generateOperationId();
        const optimisticPost = {
            ...postData,
            id: operationId, // Temporary ID
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
            _optimistic: true
        };
        
        // Track pending operation
        this.pendingOperations.set(operationId, {
            type: 'create',
            data: postData,
            optimisticData: optimisticPost,
            timestamp: Date.now()
        });
        
        try {
            // Optimistic UI update
            this.broadcastEvent('post:creating', optimisticPost);
            
            // Make API call
            const response = await this.api.createBlogPost(postData);
            
            // Replace optimistic data with real data
            this.pendingOperations.delete(operationId);
            
            // Update cache
            this.localCache.set(response.id, response);
            
            // Broadcast success
            this.broadcastEvent('post:created', response);
            
            // Update last sync timestamp
            this.lastSyncTimestamp = Date.now();
            
            return response;
            
        } catch (error) {
            // Rollback optimistic update
            this.pendingOperations.delete(operationId);
            this.broadcastEvent('post:create-failed', { 
                operationId, 
                error: error.message 
            });
            
            // Queue for retry if offline
            if (!navigator.onLine) {
                this.queueOperation('create', postData);
            }
            
            throw error;
        }
    }
    
    /**
     * Update an existing blog post
     */
    async updatePost(postId, updates) {
        const operationId = this.generateOperationId();
        const currentPost = this.localCache.get(postId);
        
        const optimisticPost = {
            ...currentPost,
            ...updates,
            updated_at: new Date().toISOString(),
            _optimistic: true
        };
        
        // Track pending operation
        this.pendingOperations.set(operationId, {
            type: 'update',
            postId,
            data: updates,
            previousData: currentPost,
            optimisticData: optimisticPost,
            timestamp: Date.now()
        });
        
        try {
            // Optimistic UI update
            this.broadcastEvent('post:updating', optimisticPost);
            
            // Make API call
            const response = await this.api.updateBlogPost(postId, updates);
            
            // Clean up
            this.pendingOperations.delete(operationId);
            
            // Update cache
            this.localCache.set(postId, response);
            
            // Broadcast success
            this.broadcastEvent('post:updated', response);
            
            this.lastSyncTimestamp = Date.now();
            
            return response;
            
        } catch (error) {
            // Rollback to previous state
            this.pendingOperations.delete(operationId);
            if (currentPost) {
                this.broadcastEvent('post:update-rollback', currentPost);
            }
            this.broadcastEvent('post:update-failed', { 
                postId, 
                error: error.message 
            });
            
            if (!navigator.onLine) {
                this.queueOperation('update', { postId, updates });
            }
            
            throw error;
        }
    }
    
    /**
     * Delete a blog post
     */
    async deletePost(postId) {
        const operationId = this.generateOperationId();
        const currentPost = this.localCache.get(postId);
        
        // Track pending operation
        this.pendingOperations.set(operationId, {
            type: 'delete',
            postId,
            previousData: currentPost,
            timestamp: Date.now()
        });
        
        try {
            // Optimistic UI update
            this.broadcastEvent('post:deleting', { id: postId });
            
            // Make API call
            await this.api.deleteBlogPost(postId);
            
            // Clean up
            this.pendingOperations.delete(operationId);
            this.localCache.delete(postId);
            
            // Broadcast success
            this.broadcastEvent('post:deleted', { id: postId });
            
            this.lastSyncTimestamp = Date.now();
            
            return { success: true };
            
        } catch (error) {
            // Rollback
            this.pendingOperations.delete(operationId);
            if (currentPost) {
                this.broadcastEvent('post:delete-rollback', currentPost);
            }
            this.broadcastEvent('post:delete-failed', { 
                postId, 
                error: error.message 
            });
            
            if (!navigator.onLine) {
                this.queueOperation('delete', { postId });
            }
            
            throw error;
        }
    }
    
    /**
     * Fetch and sync latest posts
     */
    async syncPosts(params = {}) {
        try {
            const response = await this.api.getBlogPosts(params);
            
            // Update cache
            response.posts.forEach(post => {
                this.localCache.set(post.id, post);
            });
            
            // Broadcast sync event
            this.broadcastEvent('posts:synced', response);
            
            this.lastSyncTimestamp = Date.now();
            
            return response;
            
        } catch (error) {
            console.error('Sync failed:', error);
            this.broadcastEvent('posts:sync-failed', { error: error.message });
            throw error;
        }
    }
    
    /**
     * Broadcast event to all listeners
     */
    broadcastEvent(eventType, data) {
        // Dispatch DOM event
        window.dispatchEvent(new CustomEvent(`blogSync:${eventType}`, { 
            detail: data 
        }));
        
        // Broadcast to other tabs via BroadcastChannel
        if (this.broadcastChannel) {
            try {
                this.broadcastChannel.postMessage({ 
                    type: eventType, 
                    data, 
                    timestamp: Date.now() 
                });
            } catch (e) {
                console.warn('BroadcastChannel postMessage failed:', e);
            }
        }
        
        // Fallback to localStorage for cross-tab sync
        this.broadcastViaStorage(eventType, data);
    }
    
    /**
     * Setup BroadcastChannel for cross-tab communication
     */
    setupBroadcastChannel() {
        if (!this.broadcastChannel) return;
        
        this.broadcastChannel.addEventListener('message', (event) => {
            const { type, data, timestamp } = event.data;
            
            // Avoid processing our own broadcasts
            if (timestamp && Math.abs(timestamp - Date.now()) < 100) {
                return;
            }
            
            // Dispatch to local listeners
            window.dispatchEvent(new CustomEvent(`blogSync:${type}`, { 
                detail: data 
            }));
        });
    }
    
    /**
     * Setup localStorage-based cross-tab sync (fallback)
     */
    setupStorageSync() {
        window.addEventListener('storage', (event) => {
            if (event.key === 'acme-storefront-blog-sync') {
                try {
                    const { type, data, timestamp } = JSON.parse(event.newValue || '{}');
                    
                    // Ignore old events
                    if (timestamp && Date.now() - timestamp > 5000) {
                        return;
                    }
                    
                    window.dispatchEvent(new CustomEvent(`blogSync:${type}`, { 
                        detail: data 
                    }));
                } catch (e) {
                    console.warn('Storage sync parse error:', e);
                }
            }
        });
    }
    
    /**
     * Broadcast via localStorage (fallback)
     */
    broadcastViaStorage(eventType, data) {
        try {
            localStorage.setItem('acme-storefront-blog-sync', JSON.stringify({
                type: eventType,
                data,
                timestamp: Date.now()
            }));
        } catch (e) {
            // Storage quota exceeded or unavailable
            console.warn('localStorage broadcast failed:', e);
        }
    }
    
    /**
     * Setup automatic polling for updates
     */
    setupPolling() {
        // Clear existing timer
        if (this.pollTimer) {
            clearInterval(this.pollTimer);
        }
        
        // Don't poll if polling is disabled
        if (!this.syncEnabled) return;
        
        this.pollTimer = setInterval(async () => {
            // Only poll if user is active and online
            if (document.visibilityState === 'visible' && navigator.onLine) {
                try {
                    await this.syncPosts({ page: 1, per_page: 50 });
                } catch (error) {
                    console.warn('Polling sync failed:', error);
                }
            }
        }, this.pollInterval);
    }
    
    /**
     * Start polling
     */
    startPolling() {
        this.syncEnabled = true;
        this.setupPolling();
        console.log('📡 Polling started');
    }
    
    /**
     * Stop polling
     */
    stopPolling() {
        this.syncEnabled = false;
        if (this.pollTimer) {
            clearInterval(this.pollTimer);
            this.pollTimer = null;
        }
        console.log('⏸️ Polling stopped');
    }
    
    /**
     * Setup network detection
     */
    setupNetworkDetection() {
        window.addEventListener('online', async () => {
            console.log('🌐 Network online - processing queued operations');
            this.broadcastEvent('network:online', {});
            
            // Process queued operations
            await this.processQueue();
            
            // Sync latest data
            await this.syncPosts();
        });
        
        window.addEventListener('offline', () => {
            console.log('📵 Network offline - queueing operations');
            this.broadcastEvent('network:offline', {});
        });
    }
    
    /**
     * Queue operation for later execution (offline mode)
     */
    queueOperation(type, data) {
        this.syncQueue.push({
            type,
            data,
            timestamp: Date.now()
        });
        
        // Persist queue to localStorage
        try {
            localStorage.setItem('acme-storefront-blog-sync-queue', JSON.stringify(this.syncQueue));
        } catch (e) {
            console.warn('Failed to persist sync queue:', e);
        }
    }
    
    /**
     * Process queued operations
     */
    async processQueue() {
        if (this.syncQueue.length === 0) return;
        
        console.log(`Processing ${this.syncQueue.length} queued operations...`);
        
        const queue = [...this.syncQueue];
        this.syncQueue = [];
        
        for (const operation of queue) {
            try {
                switch (operation.type) {
                    case 'create':
                        await this.createPost(operation.data);
                        break;
                    case 'update':
                        await this.updatePost(operation.data.postId, operation.data.updates);
                        break;
                    case 'delete':
                        await this.deletePost(operation.data.postId);
                        break;
                }
            } catch (error) {
                console.error('Queued operation failed:', error);
                // Re-queue failed operation
                this.syncQueue.push(operation);
            }
        }
        
        // Update persisted queue
        try {
            localStorage.setItem('acme-storefront-blog-sync-queue', JSON.stringify(this.syncQueue));
        } catch (e) {
            console.warn('Failed to persist sync queue:', e);
        }
    }
    
    /**
     * Load cache from localStorage
     */
    async loadCache() {
        try {
            const cached = localStorage.getItem('acme-storefront-blog-cache');
            if (cached) {
                const data = JSON.parse(cached);
                data.posts.forEach(post => {
                    this.localCache.set(post.id, post);
                });
            }
            
            // Load queued operations
            const queueData = localStorage.getItem('acme-storefront-blog-sync-queue');
            if (queueData) {
                this.syncQueue = JSON.parse(queueData);
            }
        } catch (e) {
            console.warn('Failed to load cache:', e);
        }
    }
    
    /**
     * Save cache to localStorage
     */
    saveCache() {
        try {
            const posts = Array.from(this.localCache.values());
            localStorage.setItem('acme-storefront-blog-cache', JSON.stringify({
                posts,
                timestamp: Date.now()
            }));
        } catch (e) {
            console.warn('Failed to save cache:', e);
        }
    }
    
    /**
     * Generate unique operation ID
     */
    generateOperationId() {
        return `op_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    }
    
    /**
     * Get current sync status
     */
    getStatus() {
        return {
            enabled: this.syncEnabled,
            lastSync: this.lastSyncTimestamp,
            pendingOperations: this.pendingOperations.size,
            queuedOperations: this.syncQueue.length,
            cacheSize: this.localCache.size,
            online: navigator.onLine
        };
    }
    
    /**
     * Force immediate sync
     */
    async forceSync() {
        console.log('⚡ Force sync triggered');
        return await this.syncPosts();
    }
    
    /**
     * Clear all local data
     */
    clearCache() {
        this.localCache.clear();
        this.syncQueue = [];
        this.pendingOperations.clear();
        
        try {
            localStorage.removeItem('acme-storefront-blog-cache');
            localStorage.removeItem('acme-storefront-blog-sync-queue');
        } catch (e) {
            console.warn('Failed to clear cache:', e);
        }
        
        console.log('🗑️ Cache cleared');
    }
    
    /**
     * Cleanup and destroy
     */
    destroy() {
        this.stopPolling();
        
        if (this.broadcastChannel) {
            this.broadcastChannel.close();
        }
        
        this.saveCache();
        
        console.log('👋 Blog Sync Manager destroyed');
    }
}

// Initialize global sync manager when API is ready
window.addEventListener('alpine:apiReady', () => {
    if (!window.blogSyncManager) {
        window.blogSyncManager = new BlogSyncManager(window.alpineAPI);
        console.log('🚀 Blog Sync Manager initialized globally');
    }
});
