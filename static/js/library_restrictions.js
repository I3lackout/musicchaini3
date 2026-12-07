async function checkAndPlay(trackId) {
    const audio = document.getElementById(`audio-${trackId}`);
    const video = document.getElementById(`data-${trackId}`);

    try {
        const res = await fetch(`/track/${trackId}/can_play`);
        const data = await res.json();

        if (data.can_play) {
            // Enable audio + video elements
            if (video) {
                video.style.pointerEvents = 'auto';
                video.style.opacity = '1.0';
                video.setAttribute('controls', 'controls');
            }

            // Show and play audio if needed
            audio.style.display = 'block';
            await audio.play();
        } else {
            alert(data.reason || "You are not allowed to play this track.");
        }
    } catch (err) {
        console.error("Error checking play permission:", err);
        alert("An error occurred while checking permission.");
    }
}

const { userFuel, creatorGas } = window.AppData || { userFuel: 0, creatorGas: 0 };

if (userFuel < -0.03 || creatorGas < -0.03) {
    disablePlayButton();
    showPopup("You're too low on resources to play this track.");
}

// Optional: Pause button behavior
document.querySelectorAll('.pause-button').forEach(btn => {
    btn.addEventListener('click', e => {
        const trackId = e.target.getAttribute('data-track-id');
        const audio = document.getElementById(`audio-${trackId}`);
        if (audio) audio.pause();
    });
});
