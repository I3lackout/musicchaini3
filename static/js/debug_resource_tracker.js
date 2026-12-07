// Debug script for resource tracker and playTrack
console.log('🔍 Debug script loaded');

// Test resource tracker button
document.addEventListener('DOMContentLoaded', () => {
    console.log('🔍 DOM loaded, checking elements...');
    
    // Check if resource tracker button exists
    const rtBtn = document.getElementById('rt-btn');
    console.log('🔍 rt-btn found:', !!rtBtn, rtBtn);
    
    if (rtBtn) {
        // Test click event
        rtBtn.addEventListener('click', () => {
            console.log('🔍 rt-btn clicked!');
            const sidebar = document.getElementById('resource-tracker-sidebar');
            console.log('🔍 sidebar found:', !!sidebar);
            
            if (sidebar) {
                sidebar.classList.toggle('show');
                console.log('🔍 sidebar classes after toggle:', sidebar.className);
            }
        });
        
        // Test pointer events
        const styles = window.getComputedStyle(rtBtn);
        console.log('🔍 rt-btn pointer-events:', styles.pointerEvents);
        console.log('🔍 rt-btn display:', styles.display);
        console.log('🔍 rt-btn z-index:', styles.zIndex);
    }
    
    // Check if sidebar exists
    const sidebar = document.getElementById('resource-tracker-sidebar');
    console.log('🔍 sidebar found on load:', !!sidebar);
    if (sidebar) {
        const styles = window.getComputedStyle(sidebar);
        console.log('🔍 sidebar left:', styles.left);
        console.log('🔍 sidebar classes:', sidebar.className);
    }
    
    // Test playTrack function
    if (typeof window.playTrack === 'function') {
        console.log('🔍 playTrack function exists:', typeof window.playTrack);
    } else {
        console.error('🔍 playTrack function NOT FOUND!');
    }
    
    // Test track elements
    const playButtons = document.querySelectorAll('.play-button');
    console.log('🔍 play buttons found:', playButtons.length);
    
    playButtons.forEach((btn, index) => {
        if (index < 3) { // Only test first 3
            console.log('🔍 play button', index, ':', btn.dataset.trackId);
            btn.addEventListener('click', () => {
                console.log('🔍 play button clicked:', btn.dataset.trackId);
            });
        }
    });
});
