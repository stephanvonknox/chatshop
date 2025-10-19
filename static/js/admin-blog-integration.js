/**
 * Professional Admin Blog Integration
 * ====================================
 * 
 * Enhanced admin panel integration with real-time sync,
 * optimistic updates, and comprehensive error handling.
 * 
 * @author Elite Backend Developer
 * @version 2.0.0
 */

class AdminBlogIntegration {
    constructor(apiClient, syncManager) {
        this.api = apiClient;
        this.sync = syncManager;
        this.init();
    }
    
    init() {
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
        
        try {
            publishBtn.disabled = true;
            publishBtn.textContent = 'Publishing...';
            publishBtn.classList.add('loading');
            
            // Use sync manager for optimistic updates
            const response = await this.sync.createPost(postData);
            
            // Show success notification
            this.api.showNotification(`🎉 Post "${postData.title}" published successfully!`, 'success');
            
            // Reset form
            this.resetForm();
            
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
     * Load posts for admin view
     */
    async loadPosts() {
        try {
            const response = await this.api.getAdminBlogPosts({ page: 1, per_page: 50 });
            this.renderAdminPosts(response.posts);
        } catch (error) {
            console.error('Failed to load admin posts:', error);
        }
    }
    
    /**
     * Render posts in admin view
     */
    renderAdminPosts(posts) {
        const container = document.querySelector('#admin-posts-list, .admin-posts-list');
        if (!container) return;
        
        const postsHTML = posts.map(post => `
            <tr data-post-id="${post.id}">
                <td>${post.title}</td>
                <td>${post.author}</td>
                <td>${post.tags ? post.tags.join(', ') : '-'}</td>
                <td>
                    <span class="status-badge status-${post.is_published ? 'published' : 'draft'}">
                        ${post.is_published ? 'Published' : 'Draft'}
                    </span>
                </td>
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
    }
    
    /**
     * Edit post
     */
    async editPost(postId) {
        this.api.showNotification('Edit functionality coming soon!', 'info');
        // TODO: Implement edit with sync manager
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

// Initialize when both API and sync manager are ready
window.addEventListener('alpine:apiReady', () => {
    // Wait a bit for sync manager to initialize
    setTimeout(() => {
        if (window.blogSyncManager && !window.adminBlogIntegration) {
            window.adminBlogIntegration = new AdminBlogIntegration(
                window.alpineAPI,
                window.blogSyncManager
            );
            console.log('✅ Admin Blog Integration initialized');
        }
    }, 100);
});
