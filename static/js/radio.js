// Radio functionality - externalized from inline scripts

// Script 1: Media controls for audio/video elements
document.addEventListener('DOMContentLoaded', function() {
    // Select all audio and video elements with unique IDs
    const audioElements = document.querySelectorAll('[id^="audio-"][id$="-audio"]');
    const videoElements = document.querySelectorAll('[id^="audio-"][id$="-video"]');

    // Function to handle video/audio control
    function handleMediaControls(mediaElement, mediaType) {
        const trackId = mediaElement.id.split('-')[1]; // Extract track ID

        // Add event listeners for play, pause, and time update
        mediaElement.addEventListener('play', function() {
            console.log(`${mediaType} ${trackId} started playing`);
        });

        mediaElement.addEventListener('pause', function() {
            console.log(`${mediaType} ${trackId} paused`);
        });

        mediaElement.addEventListener('timeupdate', function() {
            const currentTime = mediaElement.currentTime;
            const duration = mediaElement.duration;

            const playPercentage = (currentTime / duration) * 100;
            console.log(`${mediaType} ${trackId} current playtime: ${currentTime}s / ${duration}s (${playPercentage.toFixed(2)}%)`);

            // Example: You can send AJAX requests to track playtime here
            // fetch(`/track/${trackId}/update_playtime`, { method: 'POST', body: JSON.stringify({ playtime: currentTime }) });
        });

        mediaElement.addEventListener('ended', function() {
            console.log(`${mediaType} ${trackId} finished playing`);
            // Auto-play next track or handle end of media
        });
    }

    // Apply controls to all audio elements
    audioElements.forEach(function(audioElement) {
        handleMediaControls(audioElement, 'Audio');
    });

    // Apply controls to all video elements
    videoElements.forEach(function(videoElement) {
        handleMediaControls(videoElement, 'Video');
    });
});

// Script 2: Track queue management for audio
document.addEventListener('DOMContentLoaded', function() {
    // Initialize track queue
    const trackQueue = [];
    let currentTrackIndex = 0;
    let isPlaying = false;

    // Function to add track to queue
    function addToQueue(trackId) {
        if (!trackQueue.includes(trackId)) {
            trackQueue.push(trackId);
            console.log(`Track ${trackId} added to queue`);
        }
    }

    // Function to play next track in queue
    function playNextTrack() {
        if (currentTrackIndex < trackQueue.length - 1) {
            currentTrackIndex++;
            const nextTrackId = trackQueue[currentTrackIndex];
            const nextAudioElement = document.getElementById(`audio-${nextTrackId}-audio`);
            
            if (nextAudioElement) {
                nextAudioElement.play();
                isPlaying = true;
                console.log(`Playing next track: ${nextTrackId}`);
            }
        } else {
            console.log('End of queue reached');
            isPlaying = false;
        }
    }

    // Function to play previous track in queue
    function playPreviousTrack() {
        if (currentTrackIndex > 0) {
            currentTrackIndex--;
            const prevTrackId = trackQueue[currentTrackIndex];
            const prevAudioElement = document.getElementById(`audio-${prevTrackId}-audio`);
            
            if (prevAudioElement) {
                prevAudioElement.play();
                isPlaying = true;
                console.log(`Playing previous track: ${prevTrackId}`);
            }
        } else {
            console.log('Already at first track');
        }
    }

    // Auto-play next track when current track ends
    document.querySelectorAll('[id^="audio-"][id$="-audio"]').forEach(function(audioElement) {
        audioElement.addEventListener('ended', function() {
            if (isPlaying) {
                playNextTrack();
            }
        });
    });

    // Expose functions to global scope for button controls
    window.playNextTrack = playNextTrack;
    window.playPreviousTrack = playPreviousTrack;
    window.addToQueue = addToQueue;
});

// Script 3: Playtime tracking functionality - DISABLED to prevent double commits
// library.js handles all playtime tracking now
function trackPlayData(trackId, playtime) {
    // DISABLED: library.js handles playtime tracking to prevent double commits
    console.log(`🚫 radio.js playtime tracking disabled - library.js handles it for track ${trackId}`);
    return;
    
    /*
    fetch('/track/' + trackId + '/update_playtime', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.getAttribute('content')
        },
        body: JSON.stringify({
            playtime: playtime,
            timestamp: new Date().toISOString()
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            console.log(`Playtime tracked for track ${trackId}: ${playtime}s`);
        } else {
            console.error('Failed to track playtime:', data.error);
        }
    })
    .catch(error => {
        console.error('Error tracking playtime:', error);
    });
    */
}

// Script 4: Track queue management for videos
document.addEventListener('DOMContentLoaded', function() {
    // Initialize track queue for videos
    const videoTrackQueue = [];
    let currentVideoTrackIndex = 0;
    let isVideoPlaying = false;

    // Function to add video track to queue
    function addVideoToQueue(trackId) {
        if (!videoTrackQueue.includes(trackId)) {
            videoTrackQueue.push(trackId);
            console.log(`Video track ${trackId} added to queue`);
        }
    }

    // Function to play next video track in queue
    function playNextVideoTrack() {
        if (currentVideoTrackIndex < videoTrackQueue.length - 1) {
            currentVideoTrackIndex++;
            const nextTrackId = videoTrackQueue[currentVideoTrackIndex];
            const nextVideoElement = document.getElementById(`audio-${nextTrackId}-video`);
            
            if (nextVideoElement) {
                nextVideoElement.play();
                isVideoPlaying = true;
                console.log(`Playing next video track: ${nextTrackId}`);
            }
        } else {
            console.log('End of video queue reached');
            isVideoPlaying = false;
        }
    }

    // Auto-play next video track when current video ends
    document.querySelectorAll('[id^="audio-"][id$="-video"]').forEach(function(videoElement) {
        videoElement.addEventListener('ended', function() {
            if (isVideoPlaying) {
                playNextVideoTrack();
            }
        });
    });

    // Expose video functions to global scope
    window.addVideoToQueue = addVideoToQueue;
    window.playNextVideoTrack = playNextVideoTrack;
});

// Script 5: Sort order functionality
function updateSortOrder() {
    const sortOrder = document.getElementById('sort-order').value;
    console.log(`Selected sort order: ${sortOrder}`); // Debugging
    
    // Get current URL and update with new sort order
    const currentUrl = new URL(window.location);
    currentUrl.searchParams.set('sort', sortOrder);
    
    // Redirect to updated URL
    window.location.href = currentUrl;
}

// Script 6: Audio elements playtime tracking - DISABLED
// library.js handles all playtime tracking now to prevent double commits
document.addEventListener('DOMContentLoaded', function() {
    // DISABLED: library.js handles playtime tracking
    console.log('🚫 radio.js audio element playtime tracking disabled - library.js handles it');
    return;
    
    /*
    const audioElements = document.querySelectorAll('audio');
    
    audioElements.forEach(function(audio) {
        let playtimeInterval;
        let totalPlaytime = 0;
        
        audio.addEventListener('play', function() {
            // Start tracking playtime
            playtimeInterval = setInterval(function() {
                totalPlaytime += 1;
                // Update playtime every second
                if (totalPlaytime % 10 === 0) { // Send update every 10 seconds
                    const trackId = audio.id.split('-')[1];
                    trackPlayData(trackId, totalPlaytime);
                }
            }, 1000);
        });
        
        /*
        audio.addEventListener('pause', function() {
            // Stop tracking playtime
            clearInterval(playtimeInterval);
            const trackId = audio.id.split('-')[1];
            trackPlayData(trackId, totalPlaytime);
        });
        */
        
        /*
        audio.addEventListener('ended', function() {
            // Stop tracking and send final playtime
            clearInterval(playtimeInterval);
            const trackId = audio.id.split('-')[1];
            trackPlayData(trackId, totalPlaytime);
        });
        */
    });
});

// Script 7: Track interaction tracking
document.addEventListener("DOMContentLoaded", function () {
    const trackElements = document.querySelectorAll(".track");
    
    trackElements.forEach(function(trackElement) {
        const trackId = trackElement.dataset.trackId;
        
        // Track when user clicks on a track
        trackElement.addEventListener('click', function() {
            console.log(`Track ${trackId} clicked`);
            
            // Send interaction data to backend
            fetch('/track/interaction', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.getAttribute('content')
                },
                body: JSON.stringify({
                    track_id: trackId,
                    interaction_type: 'click',
                    timestamp: new Date().toISOString()
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    console.log(`Interaction tracked for track ${trackId}`);
                }
            })
            .catch(error => {
                console.error('Error tracking interaction:', error);
            });
        });
        
        // Track hover events
        let hoverStartTime;
        trackElement.addEventListener('mouseenter', function() {
            hoverStartTime = Date.now();
        });
        
        trackElement.addEventListener('mouseleave', function() {
            if (hoverStartTime) {
                const hoverDuration = Date.now() - hoverStartTime;
                if (hoverDuration > 1000) { // Only track hovers over 1 second
                    fetch('/track/interaction', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.getAttribute('content')
                        },
                        body: JSON.stringify({
                            track_id: trackId,
                            interaction_type: 'hover',
                            duration: hoverDuration,
                            timestamp: new Date().toISOString()
                        })
                    });
                }
            }
        });
    });
});
