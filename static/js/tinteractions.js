document.addEventListener("DOMContentLoaded", function () {

    // ------------------- CSRF TOKEN -------------------
    function getCSRFToken() {
        const meta = document.querySelector("meta[name='csrf-token']");
        if (meta && meta.getAttribute("content")) {
            return meta.getAttribute("content");
        }
        const input = document.querySelector("input[name='csrf_token']");
        if (input && input.value) {
            return input.value;
        }
        return "";
    }

    // ------------------- TOAST NOTIFICATIONS -------------------
    function showToast(message, type = 'info') {
        let container = document.getElementById('mc-toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'mc-toast-container';
            container.className = 'mc-toast-container';
            document.body.appendChild(container);
        }
        const toast = document.createElement('div');
        toast.className = `mc-toast mc-toast-${type}`;
        toast.textContent = message;
        container.appendChild(toast);
        requestAnimationFrame(() => {
            toast.classList.add('mc-toast-show');
        });
        setTimeout(() => {
            toast.classList.remove('mc-toast-show');
            setTimeout(() => toast.remove(), 400);
        }, 3500);
    }

    async function handleJsonResponse(res, fallbackMessage) {
        const raw = await res.text();
        let data = {};
        if (raw) {
            try {
                data = JSON.parse(raw);
            } catch (_) {
                if (res.status === 401 || raw.includes('/login') || raw.includes('Log In')) {
                    data = { error: 'Please sign in to interact with tracks.' };
                } else {
                    data = { error: raw };
                }
            }
        }

        if (!res.ok) {
            const message = data.error || data.message || fallbackMessage || res.statusText || 'Request failed.';
            const err = new Error(message);
            err.status = res.status;
            err.data = data;
            throw err;
        }

        return data;
    }

    function setButtonText(button, text, fallbackSelector = '.tbtn-text') {
        if (!button) return;
        const textEl = button.querySelector(`.u-text, .u-text-l, .u-text-b, .u-text-c, .u-text-d, .u-text-tf, .u-text-pk, ${fallbackSelector}`);
        if (textEl) {
            const childI18n = textEl.querySelector('[data-i18n]');
            if (childI18n) {
                childI18n.textContent = text;
            } else {
                textEl.textContent = text;
            }
        }
    }

    function activateButton(button) {
        if (!button) return;
        button.classList.add('active');
        const blinkEl = button.querySelector('.u-blink');
        if (blinkEl) blinkEl.classList.add('active');
        let checkEl = button.querySelector('.u-check');
        if (!checkEl) {
            checkEl = document.createElement('span');
            checkEl.className = 'tbtn-indicator u-check';
            button.appendChild(checkEl);
        }
    }

    // ------------------- BOOST -------------------
    document.querySelectorAll('.boost-button, .boost-btn').forEach(button => {
        button.addEventListener('click', function (e) {
            e.preventDefault();
            const trackId = this.dataset.trackId;
            if (trackId) boostTrack(trackId, this);
        });
    });

    function boostTrack(trackId, button) {
        if (button.disabled) return;
        button.disabled = true;

        fetch(`/boost_track`, {
            method: 'POST',
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCSRFToken(),
                "Accept": "application/json"
            },
            body: JSON.stringify({ track_id: Number(trackId) })
        })
        .then(res => handleJsonResponse(res, 'Unable to boost this track.'))
        .then(data => {
            if (data.status === 'success' || data.status === 'Boosted') {
                updateBoostCount(trackId, data.boost_count);
                setButtonText(button, 'Boosted', '.u-text-b');
                activateButton(button);
                showToast('🚀 Track boosted!', 'success');
                if (typeof window.mcRefreshScoreboard === 'function') {
                    window.mcRefreshScoreboard();
                }
            } else {
                const msg = data.message || data.error || 'Unable to boost this track.';
                showToast(`⚠️ ${msg}`, 'warning');
            }
        })
        .catch(err => {
            console.debug('Boost blocked:', err.message || err);
            showToast(`⚠️ ${err.message || 'Unable to boost this track.'}`, 'warning');
        })
        .finally(() => {
            button.disabled = false;
        });
    }

    function updateBoostCount(trackId, count) {
        document.querySelectorAll(`#boost-count-${trackId}, #boostCount_${trackId}`).forEach(el => {
            if (count !== undefined && count !== null) el.textContent = count;
        });
        document.querySelectorAll(`#boostCountSolo_${trackId}`).forEach(el => {
            el.textContent = '1';
        });
    }

    // ------------------- LIKE -------------------
    document.querySelectorAll('.like-button, .like-btn').forEach(button => {
        button.addEventListener('click', function (e) {
            e.preventDefault();
            const trackId = this.dataset.trackId;
            if (trackId) likeTrack(trackId, this);
        });
    });

    function likeTrack(trackId, button) {
        if (button.disabled) return;
        button.disabled = true;

        fetch(`/like_track`, {
            method: 'POST',
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCSRFToken(),
                "Accept": "application/json"
            },
            body: JSON.stringify({ track_id: Number(trackId) })
        })
        .then(res => handleJsonResponse(res, 'Unable to like this track.'))
        .then(data => {
            if (data.status === 'success' || data.status === 'Liked') {
                updateLikeCount(trackId, data.like_count);
                setButtonText(button, 'Liked', '.u-text-l');
                activateButton(button);
                showToast('💖 Track liked!', 'success');
            } else {
                const msg = data.message || data.error || 'Unable to like this track.';
                showToast(`⚠️ ${msg}`, 'warning');
            }
        })
        .catch(err => {
            console.debug('Like blocked:', err.message || err);
            showToast(`⚠️ ${err.message || 'Unable to like this track.'}`, 'warning');
        })
        .finally(() => {
            button.disabled = false;
        });
    }

    function updateLikeCount(trackId, count) {
        document.querySelectorAll(`#like-count-${trackId}, #likeCount_${trackId}`).forEach(el => {
            if (count !== undefined && count !== null) el.textContent = count;
        });
        document.querySelectorAll(`#likeCountSolo_${trackId}`).forEach(el => {
            el.textContent = '1';
        });
    }

    // ------------------- PROFILE FOLLOW -------------------
    const followBtn = document.getElementById('follow-button');
    if (followBtn) {
        followBtn.addEventListener('click', function (e) {
            e.preventDefault();
            const action = this.innerText.trim().toLowerCase();

            fetch(window.location.href, {
                method: 'POST',
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": getCSRFToken(),
                    "Accept": "application/json"
                },
                body: JSON.stringify({ action })
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    followBtn.innerText = action === 'follow' ? 'Unfollow' : 'Follow';
                    showToast(action === 'follow' ? '👤 Following artist!' : 'Unfollowed artist.', 'info');
                }
            })
            .catch(err => console.error('Follow error:', err));
        });
    }

    // ------------------- TRACK FOLLOW -------------------
    document.querySelectorAll('.follow-button, .follow-btn, .follower-button, .follower-btn').forEach(button => {
        // Skip profile follow button if marked as follow-button
        if (button.id === 'follow-button') return;
        button.addEventListener('click', function (e) {
            e.preventDefault();
            const trackId = this.dataset.trackId;
            if (trackId) followTrack(trackId, this);
        });
    });

    function followTrack(trackId, button) {
        if (button.disabled) return;
        button.disabled = true;

        fetch(`/follow_track/${encodeURIComponent(trackId)}`, {
            method: 'POST',
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCSRFToken(),
                "Accept": "application/json"
            }
        })
        .then(res => handleJsonResponse(res, 'Unable to follow this track.'))
        .then(data => {
            if (data.status === 'followed' || data.status === 'success') {
                setButtonText(button, 'Followed', '.u-text-tf');
                activateButton(button);
                showToast('🕵️ Following track!', 'success');
            } else if (data.status === 'unfollowed') {
                setButtonText(button, 'Follow', '.u-text-tf');
                button.classList.remove('active');
                showToast('Unfollowed track.', 'info');
            } else {
                const msg = data.message || data.error || 'Unable to follow this track.';
                showToast(`⚠️ ${msg}`, 'warning');
            }

            const followCount = data.follow_count ?? data.track_followers_count;
            if (followCount !== undefined) {
                updateFollowCount(trackId, followCount);
            }
        })
        .catch(err => {
            console.debug('Follow blocked:', err.message || err);
            showToast(`⚠️ ${err.message || 'Unable to follow this track.'}`, 'warning');
        })
        .finally(() => {
            button.disabled = false;
        });
    }

    function updateFollowCount(trackId, count) {
        document.querySelectorAll(`#follow-count-${trackId}, #followCount_${trackId}`).forEach(el => {
            if (count !== undefined && count !== null) el.textContent = count;
        });
        document.querySelectorAll(`#followCountSolo_${trackId}, #trackFollowersCountSolo_${trackId}`).forEach(el => {
            el.textContent = '1';
        });
    }

    // ------------------- DOWNLOAD -------------------
    document.querySelectorAll('.download-button, .download-btn').forEach(button => {
        button.addEventListener('click', function (e) {
            e.preventDefault();
            const filename = this.dataset.filename;
            const trackId = this.dataset.trackId;
            downloadTrack(trackId, filename, this);
        });
    });

    function downloadTrack(trackId, filename, button) {
        if (!filename && trackId) {
            showToast('⚠️ Download error: File information not available.', 'warning');
            return;
        }

        setButtonText(button, 'Preparing...', '.u-text-d');
        button.disabled = true;

        fetch(`/download_file/${encodeURIComponent(filename)}`, {
            method: 'GET',
            credentials: 'include'
        })
        .then(async res => {
            if (!res.ok) {
                let payload = {};
                try {
                    payload = await res.json();
                } catch (_) {
                    payload = { error: 'Download blocked.' };
                }
                throw new Error(payload.error || payload.message || 'Download failed.');
            }

            return res.blob().then(blob => ({ blob, res }));
        })
        .then(({ blob, res }) => {
            const disposition = res.headers.get('Content-Disposition') || '';
            const match = disposition.match(/filename="?([^";]+)"?/i);
            const dlName = match ? decodeURIComponent(match[1]) : filename;

            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = dlName;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(url);

            setButtonText(button, 'Downloaded', '.u-text-d');
            activateButton(button);
            updateDownloadCount(trackId);
            showToast('💾 Download complete!', 'success');
        })
        .catch(err => {
            console.debug('Download blocked:', err.message || err);
            showToast(`⚠️ ${err.message || 'Download failed.'}`, 'warning');
            setButtonText(button, 'Download', '.u-text-d');
            button.classList.remove('active');
        })
        .finally(() => {
            button.disabled = false;
        });
    }

    function updateDownloadCount(trackId, count) {
        document.querySelectorAll(`#download-count-${trackId}, #downloadCount_${trackId}`).forEach(el => {
            if (count !== undefined) el.textContent = count;
            else {
                const current = parseInt(el.textContent, 10) || 0;
                el.textContent = current + 1;
            }
        });
        document.querySelectorAll(`#downloadsCountSolo_${trackId}`).forEach(el => {
            el.textContent = '1';
        });
    }

    // ------------------- COMMENT -------------------
    document.querySelectorAll('.comment-button, .comment-btn').forEach(button => {
        button.addEventListener('click', function (e) {
            e.preventDefault();
            const trackId = this.dataset.trackId;
            if (trackId) openCommentPopup(trackId);
        });
    });

    function getOrCreateCommentDialog(trackId) {
        let popup = document.querySelector(`dialog#commentPopup[data-track-id="${trackId}"]`);
        if (!popup) {
            popup = document.getElementById('commentPopup');
        }
        if (!popup) {
            // Create modal dynamically if absent
            popup = document.createElement('dialog');
            popup.id = 'commentPopup';
            popup.className = 'mc-comment-dialog';
            popup.innerHTML = `
                <div class="mc-comment-modal-inner">
                    <h3 class="mc-comment-title">💬 Track Comments</h3>
                    <div id="comments-list-${trackId}" class="mc-comments-list-box"></div>
                    <form method="dialog" id="commentForm">
                        <textarea id="commentText" placeholder="Add a comment..." required></textarea>
                        <div class="mc-comment-actions">
                            <button type="submit" id="submitButtonComment" class="mc-btn-primary">Comment</button>
                            <button type="button" id="cancelButton" class="mc-btn-secondary">Cancel</button>
                        </div>
                    </form>
                </div>
            `;
            document.body.appendChild(popup);
        }
        return popup;
    }

    function openCommentPopup(trackId) {
        const popup = getOrCreateCommentDialog(trackId);
        popup.dataset.trackId = trackId;

        const form = popup.querySelector('form') || document.getElementById('commentForm');
        const submitBtn = form?.querySelector('button[type="submit"]') || document.getElementById('submitButtonComment');
        const textArea = popup.querySelector('textarea') || document.getElementById('commentText');

        if (form) form.dataset.trackId = trackId;
        if (textArea) textArea.value = '';
        if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = 'Submit';
        }

        // Attach cancel button handler
        popup.querySelectorAll('#cancelButton, .mc-btn-secondary').forEach(btn => {
            btn.onclick = (e) => {
                e.preventDefault();
                closePopup(popup);
            };
        });

        // Close on backdrop click
        popup.onclick = (e) => {
            if (e.target === popup) closePopup(popup);
        };

        // Open modal safely
        if (typeof popup.showModal === 'function') {
            try {
                if (!popup.open) popup.showModal();
            } catch (_) {
                popup.setAttribute('open', '');
            }
        } else {
            popup.setAttribute('open', '');
        }

        loadComments(trackId, submitBtn, popup);
    }

    function closePopup(popup) {
        if (!popup) return;
        if (typeof popup.close === 'function') {
            try { popup.close(); } catch (_) { popup.removeAttribute('open'); }
        } else {
            popup.removeAttribute('open');
        }
    }

    // Comment submit listener (delegated or on forms)
    document.addEventListener('submit', function (event) {
        const form = event.target;
        if (form && (form.id === 'commentForm' || form.closest('#commentPopup'))) {
            event.preventDefault();
            const popup = form.closest('dialog') || document.getElementById('commentPopup');
            const trackId = form.dataset.trackId || popup?.dataset?.trackId;
            const textArea = form.querySelector('textarea') || document.getElementById('commentText');
            const text = textArea?.value?.trim();
            const submitBtn = form.querySelector('button[type="submit"]');

            if (!text || !trackId) return;
            commentTrack(trackId, text, submitBtn, popup);
        }
    });

    function loadComments(trackId, submitBtn, popup) {
        fetch(`/track/${encodeURIComponent(trackId)}/comments`, {
            method: 'GET',
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCSRFToken(),
                "Accept": "application/json"
            }
        })
        .then(res => res.json())
        .then(data => {
            let list = document.getElementById(`comments-list-${trackId}`);
            if (!list && popup) {
                list = popup.querySelector('.mc-comments-list-box') || popup.querySelector('#comments-list');
                if (!list) {
                    list = document.createElement('div');
                    list.id = `comments-list-${trackId}`;
                    list.className = 'mc-comments-list-box';
                    const form = popup.querySelector('form');
                    if (form) form.parentNode.insertBefore(list, form);
                }
            }
            if (!list) return;

            list.style.display = 'block';
            list.innerHTML = '';

            const currentUser = (document.body.dataset.username || '').trim().toLowerCase();
            let hasUserCommented = false;
            const comments = Array.isArray(data.comments) ? data.comments : [];

            if (comments.length === 0) {
                list.innerHTML = '<p class="mc-no-comments"><em>No comments yet. Be the first!</em></p>';
            } else {
                comments.forEach(c => {
                    const isSelf = c.username && currentUser && c.username.toLowerCase() === currentUser;
                    if (isSelf) hasUserCommented = true;
                    const dateStr = c.created_at ? new Date(c.created_at).toLocaleString() : '';
                    const item = document.createElement('div');
                    item.className = 'mc-comment-item';
                    const safeUser = escapeHtml(c.username || 'User');
                    const safeText = escapeHtml(c.text || '');
                    const p = document.createElement('p');
                    p.innerHTML = `<strong>${safeUser}:</strong> ${safeText} <small class="mc-comment-time">(${escapeHtml(dateStr)})</small>`;
                    if (!isSelf && c.id) {
                        const reportBtn = document.createElement('button');
                        reportBtn.type = 'button';
                        reportBtn.className = 'mc-comment-report-btn';
                        reportBtn.title = 'Report comment or block user';
                        reportBtn.textContent = '🚩 Report';
                        reportBtn.addEventListener('click', (e) => {
                            e.preventDefault();
                            e.stopPropagation();
                            if (window.MCModeration && typeof window.MCModeration.open === 'function') {
                                window.MCModeration.open({
                                    targetType: 'comment',
                                    targetId: Number(c.id),
                                    targetUserId: c.user_id ? Number(c.user_id) : null,
                                    targetLabel: `Comment by @${c.username || 'User'}`,
                                    onBlocked: () => loadComments(trackId, submitBtn, popup)
                                });
                            }
                        });
                        p.appendChild(reportBtn);
                    }
                    item.appendChild(p);
                    list.appendChild(item);
                });
            }

            if (submitBtn) {
                submitBtn.disabled = hasUserCommented;
                submitBtn.textContent = hasUserCommented ? 'Already Commented' : 'Submit';
            }
        })
        .catch(err => console.debug('Comments load notice:', err));
    }

    function escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    function commentTrack(trackId, text, submitBtn, popup) {
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.textContent = 'Posting...';
        }

        fetch(`/track/${encodeURIComponent(trackId)}/comment`, {
            method: 'POST',
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCSRFToken(),
                "Accept": "application/json"
            },
            body: JSON.stringify({ text })
        })
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                closePopup(popup);
                updateCommentCount(trackId, data.comment_count);
                showToast('💬 Comment posted!', 'success');

                const btn = document.querySelector(`.comment-button[data-track-id="${trackId}"], .comment-btn[data-track-id="${trackId}"]`);
                if (btn) {
                    activateButton(btn);
                    setButtonText(btn, 'Commented', '.u-text-c');
                }
            } else {
                showToast(`⚠️ ${data.message || data.error || 'Comment failed.'}`, 'warning');
                if (submitBtn) {
                    submitBtn.disabled = false;
                    submitBtn.textContent = 'Retry';
                }
            }
        })
        .catch(err => {
            console.error('Comment error:', err);
            showToast('⚠️ Could not post comment. Check connection.', 'warning');
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.textContent = 'Retry';
            }
        });
    }

    function updateCommentCount(trackId, count) {
        document.querySelectorAll(`#comment-count-${trackId}, #commentCount_${trackId}`).forEach(el => {
            if (count !== undefined && count !== null) el.textContent = count;
        });
        document.querySelectorAll(`#commentCountSolo_${trackId}`).forEach(el => {
            el.textContent = '1';
        });
    }

    // ------------------- FAVOURITE -------------------
    document.querySelectorAll('.favourite-button').forEach(button => {
        button.addEventListener('click', function (e) {
            e.preventDefault();
            const trackId = this.dataset.trackId;
            if (trackId) toggleFavourite(trackId, this);
        });
    });

    function toggleFavourite(trackId, button) {
        if (button.disabled) return;
        button.disabled = true;

        fetch('/favourite', {
            method: 'POST',
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCSRFToken(),
                "Accept": "application/json"
            },
            body: JSON.stringify({ track_id: Number(trackId) })
        })
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                button.classList.toggle('active');
                const isFav = button.classList.contains('active');
                button.textContent = isFav ? '★' : '☆';
                showToast(isFav ? '⭐ Added to Favourites!' : 'Removed from Favourites.', 'info');
            } else {
                showToast(`⚠️ ${data.message || 'Favourite toggle failed.'}`, 'warning');
            }
        })
        .catch(err => {
            console.error('Favourite error:', err);
            showToast('⚠️ Network error while saving favourite.', 'warning');
        })
        .finally(() => {
            button.disabled = false;
        });
    }

});
