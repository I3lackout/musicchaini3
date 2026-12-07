// ------------------- CSRF TOKEN -------------------
const csrfToken = getCSRFToken();
function getCSRFToken() {
    const token = document.querySelector("meta[name='csrf-token']");
    return token ? token.getAttribute("content") : "";
}

document.addEventListener('click', async (e) => {
    const btn = e.target.closest("button");
    if (!btn || !btn.closest("#library-container") || btn.hasAttribute("data-playback")) return;

    const trackId = btn.dataset.trackId;
    if (!/^\d+$/.test(trackId || "")) return;

    // === 1. Handle Action Buttons (like, boost, follow, etc.) ===
    if (btn.dataset.action) {
        await handleTrackAction(trackId, btn.dataset.action);
        return;
    }

    // === 2. Handle Favourite Button ===
    if (btn.classList.contains("favourite") || btn.classList.contains("unfavourite")) {
        if (trackId) toggleFavourite(btn, trackId);
        return;
    }

    // === 3. Handle Media Toggle Button (⏯️ Play/Pause) ===
    if (btn.classList.contains("toggle-button")) {
        handleMediaToggle(btn, trackId);
        return;
    }
});

function toggleFavourite(btn, trackId) {
    btn.classList.toggle('favourite-on'); // toggle sunshine

    // Optional: server update
    fetch(`/track/${trackId}/favourite`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ toggle: true })
    }).catch(err => console.error("Favourite toggle failed:", err));
}

function handleTrackAction(trackId, actionType) {
    // 🚫 Skip comment actions — handled separately in tinteractions.js
    const ignoredActions = new Set([
        'comment', 'commented',
        'like', 'liked',
        'boost', 'boosted',
        'follow', 'followed',
        'download', 'downloaded',
        'listen', 'listened',
        'play', 'played',
        'playtime'
    ]);
    if (ignoredActions.has((actionType || '').toLowerCase())) return;

    fetch(`/track/${trackId}/action/${actionType}`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCSRFToken()
        },
        credentials: "include"
    })
    .then(async res => {
        const raw = await res.text();
        let data = {};
        try {
            data = raw ? JSON.parse(raw) : {};
        } catch (err) {
            throw new Error(`Unexpected response: ${raw.slice(0, 120)}...`);
        }

        if (!res.ok || data.error) {
            throw new Error(data.error || data.message || "Action failed");
        }

        console.log("Track action success:", data);
        return data;
    })
    .catch(err => {
        console.error("Track action error:", err);
        const message = (err && err.message) || "Something went wrong performing this action.";
        if (!/does not exist/i.test(message)) {
            alert(message);
        }
    });
}


function handleMediaToggle(button, trackId) {
    if (!trackId) return;

    const label = button.querySelector('.media-label');
    const player = wavesurfers[trackId] || videoPlayers[trackId];
    if (!label || !player) return;

    const isPlaying = isTrackPlaying[trackId];

    if (isPlaying) {
        // DISABLED: Prevent double commits - library.js already handles handleTrackPause
        // handleTrackPause(trackId, player);
        console.log(`🚫 library_helper.js handleTrackPause disabled - library.js handles it for track ${trackId}`);
        label.textContent = 'Play';
    } else {
        switchTrack(trackId, player);
        label.textContent = 'Pause';
    }
}

document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".track-background-image").forEach(el => {
        const bg = el.dataset.bg;
        if (bg) {
            console.log('Setting background image:', bg);
            
            // Simple approach: use the path as-is but add error handling
            el.style.backgroundImage = `url('${bg}')`;
            el.style.backgroundSize = 'cover';
            el.style.backgroundPosition = 'center';
            
            // Add error handling
            const img = new Image();
            img.onload = function() {
                console.log('Background image loaded successfully:', bg);
            };
            img.onerror = function() {
                console.error('Failed to load background image:', bg);
                // Set fallback background instead of hiding image
                el.style.backgroundImage = 'none';
                el.style.backgroundColor = '#2a2a2a'; // Dark fallback
                el.style.border = '2px solid #444'; // Visible border to show it's a fallback
            };
            img.src = bg;
        }
    });
});

const playBtn = document.querySelector('.play-button');

playBtn?.addEventListener('click', () => {
  playBtn.classList.toggle('active');
});
