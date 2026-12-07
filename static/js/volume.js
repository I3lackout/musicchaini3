    document.addEventListener('DOMContentLoaded', () => {
        const slider = document.getElementById('volume-8');
        slider.addEventListener('input', (e) => {
            setVolume(e.target.value);
        });

        function setVolume(v) {
            // Your volume logic here
        }
    });