// Track listened seconds independently of the media's seekable position.
window.MCPlaybackClock = function (media) {
    let previous = media.currentTime;
    let seconds = 0;
    let playing = !media.paused;
    let seeking = false;

    function sample() {
        if (seeking || media.seeking) return;
        const position = media.currentTime;
        if (playing) seconds += Math.max(0, position - previous);
        previous = position;
    }

    media.addEventListener('playing', () => {
        if (!playing) previous = media.currentTime;
        playing = true;
    });
    media.addEventListener('timeupdate', sample);
    media.addEventListener('seeking', () => { seeking = true; });
    media.addEventListener('seeked', () => {
        previous = media.currentTime;
        seeking = false;
    });
    for (const event of ['pause', 'ended']) {
        media.addEventListener(event, () => {
            sample();
            playing = false;
        });
    }

    return {
        read() {
            sample();
            return seconds;
        },
        reset() {
            previous = media.currentTime;
            seconds = 0;
            playing = false;
            seeking = false;
        },
        seek(position, move = time => { media.currentTime = time; }) {
            if (!Number.isFinite(position) || !Number.isFinite(media.duration) || media.duration <= 0) return;
            sample();
            move(Math.min(media.duration, Math.max(0, position)));
            previous = media.currentTime;
        },
    };
};
