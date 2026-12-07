
let currentTrackIndex = 0;

function nextTrack() {
    const tracks = document.querySelectorAll('.track');

    if (tracks.length === 0) return; // no tracks, exit early

    // Hide the current track
    tracks[currentTrackIndex].classList.remove('current-track');
    tracks[currentTrackIndex].style.display = 'none';

    // Move to the next track (looping back if at the end)
    currentTrackIndex = (currentTrackIndex + 1) % tracks.length;

    // Show the next track
    tracks[currentTrackIndex].classList.add('current-track');
    tracks[currentTrackIndex].style.display = 'block';
}

// Initialize first track when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    const tracks = document.querySelectorAll('.track');
    if (tracks.length > 0) {
        tracks.forEach(track => track.style.display = 'none'); // hide all
        currentTrackIndex = 0; // reset index
        tracks[0].classList.add('current-track');
        tracks[0].style.display = 'block';
    }
});
function updateSortOrder() {
    const sortOrderEl = document.getElementById('sort-order');
    if (!sortOrderEl) return; // safeguard

    const sortOrder = sortOrderEl.value;
    console.log(`Selected sort order: ${sortOrder}`);

    const currentUrl = new URL(window.location.href);
    currentUrl.searchParams.set('sort_order', sortOrder);

    console.log(`Updated URL: ${currentUrl}`);
    window.location.href = currentUrl.toString();
}
    
// Add event listener to the track type dropdown
document.querySelector('[name="track_type"]').addEventListener('change', function() {
    // Get the selected track type value
    const selectedType = this.value;

    // Create a new URLSearchParams object from the current URL query parameters
    const params = new URLSearchParams(window.location.search);

    // Set the 'track_type' query parameter based on the selected option
    params.set('track_type', selectedType);

    // Redirect to the same page with the updated query parameters
    window.location.search = params.toString();
});
