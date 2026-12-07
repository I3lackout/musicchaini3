// Live Session Create JavaScript

document.addEventListener('DOMContentLoaded', function() {
    // Toggle schedule time visibility
    const scheduleLater = document.getElementById('schedule_later');
    if (scheduleLater) {
        scheduleLater.addEventListener('change', function() {
            const scheduleGroup = document.getElementById('scheduleGroup');
            if (scheduleGroup) {
                scheduleGroup.style.display = this.checked ? 'block' : 'none';
            }
        });
    }

    // Auto-save draft
    const createSessionForm = document.getElementById('createSessionForm');
    if (createSessionForm) {
        let draftTimeout;
        createSessionForm.addEventListener('input', function() {
            clearTimeout(draftTimeout);
            draftTimeout = setTimeout(() => {
                const title = document.getElementById('title');
                const description = document.getElementById('description');
                const genre = document.getElementById('genre');
                const tags = document.getElementById('tags');
                
                localStorage.setItem('liveSessionDraft', JSON.stringify({
                    title: title ? title.value : '',
                    description: description ? description.value : '',
                    genre: genre ? genre.value : '',
                    tags: tags ? tags.value : ''
                }));
            }, 2000);
        });

        // Load draft on page load
        const draft = localStorage.getItem('liveSessionDraft');
        if (draft) {
            try {
                const data = JSON.parse(draft);
                const title = document.getElementById('title');
                const description = document.getElementById('description');
                const genre = document.getElementById('genre');
                const tags = document.getElementById('tags');
                
                if (data.title && title) title.value = data.title;
                if (data.description && description) description.value = data.description;
                if (data.genre && genre) genre.value = data.genre;
                if (data.tags && tags) tags.value = data.tags;
            } catch (e) {
                console.error('Error loading draft:', e);
                localStorage.removeItem('liveSessionDraft');
            }
        }

        // Clear draft on successful submit
        createSessionForm.addEventListener('submit', function() {
            localStorage.removeItem('liveSessionDraft');
        });
    }

    // Form validation enhancements
    const titleInput = document.getElementById('title');
    if (titleInput) {
        titleInput.addEventListener('input', function() {
            const title = this.value.trim();
            if (title.length < 3) {
                this.setCustomValidity('Session title must be at least 3 characters long');
            } else if (title.length > 100) {
                this.setCustomValidity('Session title must be less than 100 characters');
            } else {
                this.setCustomValidity('');
            }
        });
    }

    // Character counter for description
    const descriptionTextarea = document.getElementById('description');
    if (descriptionTextarea) {
        const maxLength = 500;
        
        // Add character counter display if it doesn't exist
        let counter = document.getElementById('description-counter');
        if (!counter) {
            counter = document.createElement('small');
            counter.id = 'description-counter';
            counter.className = 'text-muted';
            counter.style.cssText = 'float: right; margin-top: -10px;';
            descriptionTextarea.parentNode.appendChild(counter);
        }
        
        function updateCounter() {
            const remaining = maxLength - descriptionTextarea.value.length;
            counter.textContent = `${remaining} characters remaining`;
            counter.style.color = remaining < 50 ? '#dc3545' : '#6c757d';
        }
        
        descriptionTextarea.addEventListener('input', updateCounter);
        updateCounter();
        
        descriptionTextarea.addEventListener('input', function() {
            if (this.value.length > maxLength) {
                this.value = this.value.substring(0, maxLength);
                updateCounter();
            }
        });
    }

    // Enhanced file upload handling
    const mediaFileInput = document.getElementById('media_file');
    if (mediaFileInput) {
        mediaFileInput.addEventListener('change', function(e) {
            const file = e.target.files[0];
            if (file) {
                const maxSize = 100 * 1024 * 1024; // 100MB
                const allowedTypes = ['audio/', 'video/'];
                
                if (!allowedTypes.some(type => file.type.startsWith(type))) {
                    alert('Please select an audio or video file');
                    this.value = '';
                    return;
                }
                
                if (file.size > maxSize) {
                    alert('File size must be less than 100MB');
                    this.value = '';
                    return;
                }
                
                // Show file info
                const fileInfo = document.createElement('small');
                fileInfo.className = 'text-success d-block mt-1';
                fileInfo.textContent = `Selected: ${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`;
                
                // Remove previous file info if exists
                const existingInfo = this.parentNode.querySelector('.text-success');
                if (existingInfo) {
                    existingInfo.remove();
                }
                
                this.parentNode.appendChild(fileInfo);
            }
        });
    }

    // Stream URL validation
    const streamUrlInput = document.getElementById('stream_url');
    if (streamUrlInput) {
        streamUrlInput.addEventListener('blur', function() {
            const url = this.value.trim();
            if (url && !isValidUrl(url)) {
                this.setCustomValidity('Please enter a valid URL (e.g., https://example.com/stream)');
            } else {
                this.setCustomValidity('');
            }
        });
    }

    // Preview image URL validation
    const previewImageUrlInput = document.getElementById('preview_image_url');
    if (previewImageUrlInput) {
        previewImageUrlInput.addEventListener('blur', function() {
            const url = this.value.trim();
            if (url && !isValidUrl(url)) {
                this.setCustomValidity('Please enter a valid image URL');
            } else {
                this.setCustomValidity('');
            }
        });
    }

    // Start time validation
    const startTimeInput = document.getElementById('start_time');
    if (startTimeInput) {
        startTimeInput.addEventListener('blur', function() {
            const timeStr = this.value.trim();
            if (timeStr && !isValidDateTime(timeStr)) {
                this.setCustomValidity('Please enter a valid date and time (YYYY-MM-DD HH:MM)');
            } else {
                this.setCustomValidity('');
            }
        });
    }

    // Helper functions
    function isValidUrl(string) {
        try {
            const url = new URL(string);
            return url.protocol === 'http:' || url.protocol === 'https:';
        } catch (_) {
            return false;
        }
    }

    function isValidDateTime(dateStr) {
        const regex = /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/;
        if (!regex.test(dateStr)) return false;
        
        const date = new Date(dateStr);
        return date instanceof Date && !isNaN(date);
    }

    // Form submission feedback
    if (createSessionForm) {
        createSessionForm.addEventListener('submit', function(e) {
            const submitBtn = this.querySelector('button[type="submit"]');
            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Creating Session...';
                
                // Re-enable after 10 seconds in case of issues
                setTimeout(() => {
                    submitBtn.disabled = false;
                    submitBtn.innerHTML = 'Start Live Session';
                }, 10000);
            }
        });
    }
});
