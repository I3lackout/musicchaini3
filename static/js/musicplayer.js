// Get the audio element
var audio = document.getElementById("myAudio");

// Remove the default controls
audio.removeAttribute("controls");

// Add custom controls
var playButton = document.createElement("button");
playButton.textContent = "Play";
playButton.addEventListener("click", function() {
  if (audio.paused) {
    audio.play();
    playButton.textContent = "Pause";
  } else {
    audio.pause();
    playButton.textContent = "Play";
  }
});
document.body.appendChild(playButton);

var stopButton = document.createElement("button");
stopButton.textContent = "Stop";
stopButton.addEventListener("click", function() {
  audio.pause();
  audio.currentTime = 0;
  playButton.textContent = "Play";
});
document.body.appendChild(stopButton);
