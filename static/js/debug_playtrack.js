// Debug script for playTrack functionality
console.log('🎵 Debug playTrack script loaded');

document.addEventListener('DOMContentLoaded', () => {
    console.log('🎵 DOM loaded, checking playTrack functionality...');
    
    // Wait a bit for library.js to finish loading and exposing functions
    setTimeout(() => {
        // Check if playTrack function exists
        if (typeof window.playTrack === 'function') {
            console.log('✅ playTrack function exists');
        } else {
            console.error('❌ playTrack function NOT found!');
        }
        
        // Check WaveSurfer
        if (typeof WaveSurfer !== 'undefined') {
            console.log('✅ WaveSurfer is available');
        } else {
            console.error('❌ WaveSurfer NOT available!');
        }
        
        // Check players
        console.log('🎵 wavesurfers:', window.wavesurfers);
        console.log('🎵 videoPlayers:', window.videoPlayers);
    }, 500);
    
    // Test first track
    setTimeout(() => {
        const firstPlayButton = document.querySelector('.play-button[data-track-id]');
        if (firstPlayButton) {
            const trackId = firstPlayButton.dataset.trackId;
            console.log('🎵 Found first play button with trackId:', trackId);
            
            // Check if player exists
            const player = window.wavesurfers?.[trackId] || window.videoPlayers?.[trackId];
            console.log('🎵 Player for track:', trackId, player);
            
            if (!player) {
                console.error('❌ No player found for track:', trackId);
                
                // Try to find audio/video elements
                const audioEl = document.getElementById(`audio-${trackId}`);
                const videoEl = document.querySelector(`video[data-track-id="${trackId}"]`);
                
                console.log('🎵 Audio element:', audioEl);
                console.log('🎵 Video element:', videoEl);
                
                if (audioEl) {
                    console.log('🎵 Audio element src:', audioEl.src);
                }
                if (videoEl) {
                    console.log('🎵 Video element src:', videoEl.src);
                }
            }
        }
    }, 2000);
});
