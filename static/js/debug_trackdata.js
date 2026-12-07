// Debug script to check track data
console.log('🔍 Debug trackdata script loaded');

document.addEventListener('DOMContentLoaded', () => {
    console.log('🔍 DOM loaded, checking track data...');
    
    // Check if appData exists
    if (typeof window.appData !== 'undefined') {
        console.log('🔍 appData found:', window.appData);
        console.log('🔍 userFuel:', window.appData.userFuel);
        console.log('🔍 playlist length:', window.appData.playlist?.length);
        
        if (window.appData.playlist && window.appData.playlist.length > 0) {
            const firstTrack = window.appData.playlist[0];
            console.log('🔍 First track:', firstTrack);
            console.log('🔍 First track audioSrc:', firstTrack.audioSrc);
            console.log('🔍 First track videoSrc:', firstTrack.videoSrc);
            
            // Check if URLs are properly formed
            if (firstTrack.audioSrc && firstTrack.audioSrc.includes('/uploads/')) {
                console.log('✅ First track audio URL looks valid');
            } else {
                console.error('❌ First track audio URL invalid or missing');
            }
            
            if (firstTrack.videoSrc && firstTrack.videoSrc.includes('/uploads/')) {
                console.log('✅ First track video URL looks valid');
            } else {
                console.error('❌ First track video URL invalid or missing');
            }
        } else {
            console.error('❌ No playlist data found in appData');
        }
    } else {
        console.error('❌ appData not found');
    }
    
    // Check track data in HTML template
    const firstTrackDiv = document.querySelector('.track');
    if (firstTrackDiv) {
        const trackId = firstTrackDiv.querySelector('[data-track-id]')?.dataset.trackId;
        console.log('🔍 First track ID from HTML:', trackId);
        
        // Check audio element
        const audioEl = document.getElementById(`audio-${trackId}`);
        if (audioEl) {
            console.log('🔍 Audio element src:', audioEl.src);
            console.log('🔍 Audio element source src:', audioEl.querySelector('source')?.src);
        }
        
        // Check video element
        const videoEl = document.querySelector(`video[data-track-id="${trackId}"]`);
        if (videoEl) {
            console.log('🔍 Video element src:', videoEl.src);
            console.log('🔍 Video element source src:', videoEl.querySelector('source')?.src);
        }
        
        // Check waveform container
        const waveformContainer = document.getElementById(`waveform-${trackId}`);
        if (waveformContainer) {
            console.log('🔍 Waveform container data-audio-url:', waveformContainer.dataset.audioUrl);
        }
    } else {
        console.error('❌ No track div found');
    }
});
