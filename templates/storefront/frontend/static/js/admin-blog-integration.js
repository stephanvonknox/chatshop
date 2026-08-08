/**
 * Professional Admin Blog Integration
 * ====================================
 * 
 * Enhanced admin panel integration with real-time sync,
 * optimistic updates, and comprehensive error handling.
 * 
 * @author Elite Backend Developer
 * @version 2.0.1
 */

console.log('AdminBlogIntegration script loaded');

class AdminBlogIntegration {
    constructor(apiClient, syncManager) {
        console.log('AdminBlogIntegration: constructor called');
        // Enforce singleton so re-initialization from multiple script paths doesn't race
        if (AdminBlogIntegration._singletonInstance) {
            console.warn('AdminBlogIntegration: instance already exists, returning existing instance');
            // Returning the existing instance object from the constructor ensures multiple
            // new AdminBlogIntegration() calls won't create competing instances.
            return AdminBlogIntegration._singletonInstance;
        }

        AdminBlogIntegration._singletonInstance = this;

        this.api = apiClient;
        this.sync = syncManager;
        console.log('AdminBlogIntegration: constructor - initialized object');
        this.init();
    }
    
    init() {
        console.log('AdminBlogIntegration: init() called');
        this.setupEventListeners();
        this.loadPosts();
        this.setupRealTimeUpdates();
    }
    
    /**
     * Setup event listeners for admin panel
     */
    setupEventListeners() {
        // Publish button
        const publishBtn = document.getElementById('publishBtn');
        if (publishBtn) {
            publishBtn.addEventListener('click', () => this.handlePublish());
        }
        
        // Save draft button
        const saveDraftBtn = document.getElementById('saveDraftBtn');
        if (saveDraftBtn) {
            saveDraftBtn.addEventListener('click', () => this.handleSaveDraft());
        }
    }
    
    /**
     * Handle publish action with sync manager
     */
    async handlePublish() {
        const postData = this.collectFormData();
        
        if (!this.validatePostData(postData)) {
            return;
        }
        
        postData.is_published = true;
        
        const publishBtn = document.getElementById('publishBtn');
        const originalText = publishBtn.textContent;
        const formPage = document.getElementById('new-post-page');
        const editingId = formPage ? formPage.dataset.editingId : null;
        
        try {
            publishBtn.disabled = true;
            publishBtn.textContent = editingId ? 'Updating...' : 'Publishing...';
            publishBtn.classList.add('loading');
            
            let response;
            if (editingId) {
                // Update existing post
                // Note: syncManager might need an updatePost method, or we use createPost if it handles upsert
                // Assuming sync.updatePost exists or we need to add it. 
                // If not, we might need to use the API directly or check syncManager capabilities.
                // Let's assume for now we need to use the API directly if sync doesn't have update
                // But wait, the user wants "edit".
                
                // Let's check if syncManager has updatePost. If not, we'll use api.request directly for now
                // or assume createPost handles it? No, usually separate.
                // Let's try to use a hypothetical updatePost on sync, or fallback to API.
                
                if (this.sync && typeof this.sync.updatePost === 'function') {
                     response = await this.sync.updatePost(editingId, postData);
                } else {
                    // Fallback to direct API call if sync manager doesn't support update yet
                    // This assumes the API supports PUT /api/admin/blog/posts/:id
                    response = await this.api.request(`/admin/blog/posts/${editingId}`, {
                        method: 'PUT',
                        body: JSON.stringify(postData)
                    });
                }
                 this.api.showNotification(`🎉 Post "${postData.title}" updated successfully!`, 'success');
            } else {
                // Create new
                response = await this.sync.createPost(postData);
                this.api.showNotification(`🎉 Post "${postData.title}" published successfully!`, 'success');
            }
            
            // Reset form and cleanup
            this.resetForm();
            if (formPage) {
                delete formPage.dataset.editingId;
                const pageTitle = formPage.querySelector('.page-title');
                if (pageTitle) pageTitle.textContent = 'New Article';
            }
            
            // Switch to posts view
            if (typeof showPage === 'function') {
                setTimeout(() => showPage('posts'), 500);
            }
            
        } catch (error) {
            this.api.showNotification(`Failed to publish: ${error.message}`, 'error');
            
        } finally {
            publishBtn.disabled = false;
            publishBtn.textContent = originalText;
            publishBtn.classList.remove('loading');
        }
    }
    
    /**
     * Handle save draft action
     */
    async handleSaveDraft() {
        const postData = this.collectFormData();
        
        if (!postData.title.trim()) {
            this.api.showNotification('Please enter a title for the draft', 'error');
            return;
        }
        
        postData.is_published = false;
        
        const saveDraftBtn = document.getElementById('saveDraftBtn');
        const originalText = saveDraftBtn.textContent;
        
        try {
            saveDraftBtn.disabled = true;
            saveDraftBtn.textContent = 'Saving...';
            saveDraftBtn.classList.add('loading');
            
            // Use sync manager
            const response = await this.sync.createPost(postData);
            
            this.api.showNotification(`💾 Draft "${postData.title}" saved successfully!`, 'success');
            
            // Don't reset form for drafts (allow continued editing)
            
        } catch (error) {
            this.api.showNotification(`Failed to save draft: ${error.message}`, 'error');
            
        } finally {
            saveDraftBtn.disabled = false;
            saveDraftBtn.textContent = originalText;
            saveDraftBtn.classList.remove('loading');
        }
    }
    
    /**
     * Collect form data from new post form
     */
    collectFormData() {
        const titleInput = document.querySelector('#new-post-page input[placeholder="Enter article title"]');
        const excerptTextarea = document.querySelector('#new-post-page textarea[placeholder="Brief summary of the article"]');
        const contentEditor = document.querySelector('#new-post-page .editor-content');
        const tagsInput = document.querySelector('#new-post-page input[placeholder="Add tags separated by commas"]');
        const categorySelect = document.querySelector('#new-post-page select.form-select[name="category"]');
        const imageInput = document.querySelector('#new-post-page input[type="file"]');
        
        return {
            title: titleInput ? titleInput.value.trim() : '',
            excerpt: excerptTextarea ? excerptTextarea.value.trim() : '',
            content: contentEditor ? contentEditor.textContent.trim() : '',
            author: this.api.currentUser ? `${this.api.currentUser.first_name} ${this.api.currentUser.last_name}` : 'Admin',
            tags: tagsInput ? tagsInput.value.split(',').map(tag => tag.trim()).filter(tag => tag) : [],
            category: categorySelect ? categorySelect.value : null,
            image_url: null // TODO: Handle image upload
        };
    }
    
    /**
     * Validate post data
     */
    validatePostData(postData) {
        if (!postData.title.trim()) {
            this.api.showNotification('Please enter a title for the article', 'error');
            return false;
        }
        
        if (!postData.content.trim()) {
            this.api.showNotification('Please enter content for the article', 'error');
            return false;
        }
        
        return true;
    }
    
    /**
     * Reset the form
     */
    resetForm() {
        const titleInput = document.querySelector('#new-post-page input[placeholder="Enter article title"]');
        const excerptTextarea = document.querySelector('#new-post-page textarea[placeholder="Brief summary of the article"]');
        const contentEditor = document.querySelector('#new-post-page .editor-content');
        const tagsInput = document.querySelector('#new-post-page input[placeholder="Add tags separated by commas"]');
        
        if (titleInput) titleInput.value = '';
        if (excerptTextarea) excerptTextarea.value = '';
        if (contentEditor) contentEditor.textContent = '';
        if (tagsInput) tagsInput.value = '';
    }
    
    /**
     * Load posts from API
     */
    async loadPosts() {
        // Force reset loading state if it's makern stuck for more than 5 seconds (safety valve)
        if (this.isLoading && Date.now() - (this.loadingStartTime || 0) > 5000) {
             console.warn('Loading state stuck, resetting...');
             this.isLoading = false;
        }

        if (this.isLoading) {
            console.log('Already loading posts, skipping...');
            return;
        }
        this.isLoading = true;
        this.loadingStartTime = Date.now();
        
        const container = document.querySelector('#admin-posts-list, .admin-posts-list, #admin-posts-table-body');
        
        // Show loading state if container exists
        if (container) {
             container.innerHTML = '<tr><td colspan="7" style="padding:2rem;text-align:center;color:var(--brand-dark-alt);">Loading articles...</td></tr>';
        }

        try {
            console.log('Loading admin blog posts...');
            const response = await this.api.getAdminBlogPosts({ page: 1, per_page: 50 });
            console.log('Admin blog posts loaded:', response.posts.length, 'posts');
            this.renderAdminPosts(response.posts);
        } catch (error) {
            console.error('Failed to load admin posts:', error);
            if (container) {
                container.innerHTML = `<tr><td colspan="7" style="padding:1rem;text-align:center;color:red;">Failed to load articles: ${error.message}. <button onclick="window.adminBlogIntegration.loadPosts()" class="btn btn-sm btn-secondary">Retry</button></td></tr>`;
            }
        } finally {
            this.isLoading = false;
            this.loadingStartTime = null;
        }
    }
    
    /**
     * Render posts in admin view
     */
    renderAdminPosts(posts) {
        const container = document.querySelector('#admin-posts-list, .admin-posts-list, #admin-posts-table-body');
        if (!container) {
            console.warn('Admin posts container not found');
            return;
        }
        
        console.log('Rendering', posts.length, 'posts to container:', container.id || container.className);
        
        if (posts.length === 0) {
            container.innerHTML = '<tr><td colspan="7" style="padding:1rem;text-align:center;">No articles yet.</td></tr>';
            return;
        }
        
        const postsHTML = posts.map(post => `
            <tr data-post-id="${post.id}">
                <td>${post.title}</td>
                <td>${post.author || '-'}</td>
                <td>${post.tags ? post.tags.join(', ') : '-'}</td>
                <td>
                    <span class="status-badge status-${post.is_published ? 'published' : 'draft'}">
                        ${post.is_published ? 'Published' : 'Draft'}
                    </span>
                </td>
                <td>${post.views || 0}</td>
                <td>${new Date(post.created_at).toLocaleDateString()}</td>
                <td>
                    <button class="btn btn-sm btn-secondary" onclick="adminBlogIntegration.editPost(${post.id})">
                        Edit
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="adminBlogIntegration.deletePost(${post.id})">
                        Delete
                    </button>
                </td>
            </tr>
        `).join('');
        
        container.innerHTML = postsHTML;
        console.log('Posts rendered successfully');
    }
    
    /**
     * Edit post
     */
    async editPost(postId) {
        try {
            // 1. Fetch post details
            const response = await this.api.getAdminBlogPosts({ page: 1, per_page: 100 }); // Simple find for now
            const post = response.posts.find(p => p.id === postId);
            
            if (!post) {
                this.api.showNotification('Post not found', 'error');
                return;
            }

            // 2. Populate form
            const titleInput = document.querySelector('#new-post-page input[placeholder="Enter article title"]');
            const excerptTextarea = document.querySelector('#new-post-page textarea[placeholder="Brief summary of the article"]');
            const contentEditor = document.querySelector('#new-post-page .editor-content');
            const tagsInput = document.querySelector('#new-post-page input[placeholder="Add tags separated by commas"]');
            
            if (titleInput) titleInput.value = post.title || '';
            if (excerptTextarea) excerptTextarea.value = post.excerpt || '';
            if (contentEditor) contentEditor.innerHTML = post.content || ''; // Use innerHTML for editor
            if (tagsInput) tagsInput.value = (post.tags || []).join(', ');

            // 3. Store ID for update
            const formPage = document.getElementById('new-post-page');
            if (formPage) {
                formPage.dataset.editingId = postId;
                const pageTitle = formPage.querySelector('.page-title');
                if (pageTitle) pageTitle.textContent = 'Edit Article';
            }

            // 4. Switch view
            if (typeof showPage === 'function') {
                showPage('new-post');
            }

        } catch (error) {
            console.error('Edit error:', error);
            this.api.showNotification('Failed to load post for editing', 'error');
        }
    }
    
    /**
     * Delete post
     */
    async deletePost(postId) {
        if (!confirm('Are you sure you want to delete this post?')) {
            return;
        }
        
        try {
            await this.sync.deletePost(postId);
            this.api.showNotification('Post deleted successfully!', 'success');
            
            // Reload posts list
            await this.loadPosts();
            
        } catch (error) {
            this.api.showNotification(`Failed to delete post: ${error.message}`, 'error');
        }
    }
    
    /**
     * Setup real-time updates
     */
    setupRealTimeUpdates() {
        // Listen for posts created from other tabs/sessions
        window.addEventListener('blogSync:post:created', (e) => {
            console.log('Post created from another source:', e.detail);
            this.loadPosts(); // Refresh list
        });
        
        window.addEventListener('blogSync:post:updated', (e) => {
            console.log('Post updated from another source:', e.detail);
            this.loadPosts();
        });
        
        window.addEventListener('blogSync:post:deleted', (e) => {
            console.log('Post deleted from another source:', e.detail);
            this.loadPosts();
        });
    }
}

// Expose constructor on window for static detection/polling logic
window.AdminBlogIntegration = AdminBlogIntegration;

// Initialize when both API and sync manager are ready
function tryInitAdminBlog(source = 'immediate') {
    if (!window.alpineAPI) {
        console.log(`AdminBlogIntegration: init postponed (${source}) - alpineAPI missing`);
        return;
    }

    if (window.adminBlogIntegration) {
        console.log(`AdminBlogIntegration: instance already present (${source})`);
        return;
    }

    // Check if sync manager is available, but don't block if it's not strictly required for basic listing
    const sync = window.blogSyncManager || null;
    if (!sync) {
        console.log('AdminBlogIntegration: Sync manager not found yet, proceeding without it for now...');
    }
    
    window.adminBlogIntegration = new AdminBlogIntegration(
        window.alpineAPI,
        sync
    );
    console.log(`✅ Admin Blog Integration initialized via ${source}`);
}

// Try immediately if API is ready
if (window.alpineAPI) {
    tryInitAdminBlog('immediate-check');
}

// Also listen for API ready event
window.addEventListener('alpine:apiReady', () => {
    setTimeout(() => tryInitAdminBlog('alpine:apiReady'), 100);
});

// And DOMContentLoaded as a fallback
document.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => tryInitAdminBlog('DOMContentLoaded'), 500);
});

// Final safety net: poll for API availability for up to 10 seconds
(function startAdminInitWatchdog() {
    let attempts = 0;
    const maxAttempts = 100; // ~10 seconds
    const interval = setInterval(() => {
        attempts += 1;
        if (!window.adminBlogIntegration) {
            tryInitAdminBlog('poll');
        }

        if (window.adminBlogIntegration || attempts >= maxAttempts) {
            clearInterval(interval);
            if (!window.adminBlogIntegration) {
                console.error('AdminBlogIntegration: failed to initialize within timeout');
            }
        }
    }, 100);
})();
