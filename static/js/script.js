// Fetch tracks from backend
fetch('/tracks')
    .then(response => response.json())
    .then(tracksData => {
        const trackList = document.getElementById('track-list');
        trackList.innerHTML = '';
        tracksData.forEach(track => {
            const li = document.createElement('li');
            li.textContent = `${track.title} - ${track.artist}`;
            li.addEventListener('click', () => playTrack(track));
            trackList.appendChild(li);
        });
    });

// Function to play a track
function playTrack(track) {
    const audioPlayer = document.getElementById('audio-player');
    
    // Set audio source and play
    audioPlayer.src = `/audio/${track.static/uploaded_files}`;;
    audioPlayer.play();
}