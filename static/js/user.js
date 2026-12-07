document.querySelectorAll('.track-background-image').forEach(div => {
    const bg = div.dataset.bg;
    if (bg) {
        console.log('Setting background image:', bg);
        div.style.backgroundImage = `url('${bg}')`;
        div.style.backgroundSize = 'cover';
        div.style.backgroundPosition = 'center';
        div.style.borderRadius = '20px';
        div.style.width = '100%';
        div.style.height = '130px';
        
        // Add error handling
        const img = new Image();
        img.onload = function() {
            console.log('Background image loaded successfully:', bg);
        };
        img.onerror = function() {
            console.error('Failed to load background image:', bg);
            // Set fallback background instead of hiding image
            div.style.backgroundImage = 'none';
            div.style.backgroundColor = '#2a2a2a'; // Dark fallback
            div.style.border = '2px solid #444'; // Visible border to show it's a fallback
        };
        img.src = bg;
    }
});