(() => {
  const metaEl = document.getElementById("adCampaignMeta");
  if (!metaEl) {
    return;
  }

  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

  const recordUrl = metaEl.dataset.recordUrl;
  const campaignId = metaEl.dataset.campaignId;
  const campaignTitle = metaEl.dataset.campaignTitle || "Campaign";
  const rewardMode = (metaEl.dataset.rewardMode || "").toLowerCase();
  const embedMode = (metaEl.dataset.embedMode || "").toLowerCase();
  const isBanner = embedMode === "banner";
  const BANNER_MAX_SECONDS = 90;
  const embedProvider = (metaEl.dataset.embedProvider || "").toLowerCase();
  const aiaRate = parseFloat(metaEl.dataset.aiaRate || "0.25");
  const minSeconds = parseInt(metaEl.dataset.aiaMin || "6", 10);
  const isActive = metaEl.dataset.isActive === "1";
  const canEngage = metaEl.dataset.canEngage !== "0";
  const youtubeVideoId = metaEl.dataset.youtubeId || "";
  const embedSrc = metaEl.dataset.embedSrc || metaEl.dataset.contentUrl || "";

  const playBtn = document.getElementById("adPlayBtn");
  const pauseBtn = document.getElementById("adPauseBtn");
  const claimBtn = document.getElementById("adClaimBtn");
  const resetBtn = document.getElementById("adResetBtn");
  const elapsedDisplay = document.getElementById("adElapsedSeconds");
  const projectedDisplay = document.getElementById("adProjectedAia");
  const statusMessage = document.getElementById("adStatusMessage");
  const currentTimeDisplay = document.getElementById("adCurrentTime");
  const totalDurationDisplay = document.getElementById("adTotalDuration");
  const totalViewsDisplay = document.getElementById("adTotalViews");
  const budgetRemainingDisplay = document.getElementById("adBudgetRemaining");
  const campaignSecondsDisplay = document.getElementById("adCampaignSeconds");
  const campaignAiaDisplay = document.getElementById("adCampaignAia");
  const campaignRewardMcccDisplay = document.getElementById("adCampaignRewardMccc");
  const campaignRewardFuelDisplay = document.getElementById("adCampaignRewardFuel");
  const campaignRewardGasDisplay = document.getElementById("adCampaignRewardGas");
  const userSecondsDisplay = document.getElementById("userAdSeconds");
  const userAiaDisplay = document.getElementById("userAdAia");
  const userMcccDisplay = document.getElementById("userAdMccc");
  const userFuelDisplay = document.getElementById("userAdFuel");
  const userGasDisplay = document.getElementById("userAdGas");

  const canRecord = Boolean(recordUrl);

  if (!playBtn || !pauseBtn || !claimBtn || !resetBtn || !elapsedDisplay || !projectedDisplay || !statusMessage) {
    return;
  }

  const creativeVideo = document.getElementById("adCreativeVideo");
  const creativeAudio = document.getElementById("adCreativeAudio");
  const youtubeContainer = document.getElementById("youtubeAdPlayer");
  const isSoundCloud = embedProvider === "soundcloud";
  const soundcloudFrame = isSoundCloud ? document.getElementById("adCreativeFrame") : null;

  if (!canEngage) {
    if (creativeVideo) {
      creativeVideo.controls = false;
    }
    if (creativeAudio) {
      creativeAudio.controls = false;
    }
  }

  let soundcloudEnabled = Boolean(isSoundCloud && soundcloudFrame);
  let scWidget = null;
  let scReady = false;
  let scRequestedPlay = false;
  let scApiPromise = null;
  let scInitPromise = null;
  let soundcloudPositionSeconds = 0;

  const supportsBasePlaybackEvents = !!creativeVideo || !!creativeAudio;
  const initialYouTube = embedMode === "youtube" && youtubeVideoId && youtubeContainer;
  let youtubeEnabled = initialYouTube;
  let supportsPlaybackEvents = supportsBasePlaybackEvents || youtubeEnabled || soundcloudEnabled;
  const recalcPlaybackSupport = () => {
    supportsPlaybackEvents = supportsBasePlaybackEvents || youtubeEnabled || soundcloudEnabled;
  };

  let elapsedSeconds = 0;
  let claimed = false;
  let tracking = false;
  let rafId = null;
  let lastTick = null;
  let fatalError = false;

  let ytPlayer = null;
  let ytReady = false;
  let ytRequestedPlay = false;
  let ytApiPromise = null;
  let ytInitPromise = null;

  const installYoutubeFallback = () => {
    if (!youtubeContainer || !embedSrc) {
      return;
    }
    youtubeContainer.innerHTML = "";
    const iframe = document.createElement("iframe");
    iframe.id = "adCreativeFrame";
    iframe.src = embedSrc;
    iframe.title = campaignTitle;
    iframe.width = "100%";
    iframe.height = "360";
    iframe.frameBorder = "0";
    iframe.allow =
      "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
    iframe.allowFullscreen = true;
    youtubeContainer.appendChild(iframe);
    if (statusMessage) {
      statusMessage.textContent =
        "⚠️ Unable to load the YouTube player due to browser restrictions. Use the embedded video above.";
      statusMessage.className = "small text-warning";
    }
  };

  const formatTime = (seconds) => {
    if (!Number.isFinite(seconds) || seconds < 0) {
      return "00:00";
    }
    const rounded = Math.floor(seconds);
    const mins = Math.floor(rounded / 60);
    const secs = rounded % 60;
    return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  };

  const formatElapsed = () => Math.floor(elapsedSeconds).toString();

  const updateDisplays = () => {
    elapsedDisplay.textContent = formatElapsed();
    const projected = Math.max(aiaRate * elapsedSeconds, elapsedSeconds >= minSeconds ? 1 : 0);
    projectedDisplay.textContent = projected.toFixed(2);
    if (currentTimeDisplay) {
      if (youtubeEnabled && ytPlayer && typeof ytPlayer.getCurrentTime === "function") {
        const ytTime = ytPlayer.getCurrentTime();
        if (Number.isFinite(ytTime)) {
          currentTimeDisplay.textContent = formatTime(ytTime);
        }
      } else if (isSoundCloud && scReady) {
        currentTimeDisplay.textContent = formatTime(soundcloudPositionSeconds);
      } else if (!youtubeEnabled) {
        currentTimeDisplay.textContent = formatTime(elapsedSeconds);
      }
    }
  };

  const enableClaimIfReady = () => {
    if (!canEngage) {
      claimBtn.disabled = true;
      return;
    }
    if (elapsedSeconds >= minSeconds) {
      claimBtn.disabled = false;
    }
  };

  const tick = (timestamp) => {
    if (!tracking) {
      return;
    }
    
    // Safety check: ensure media is actually playing
    let isPlaying = true;
    if (youtubeEnabled && ytPlayer && typeof ytPlayer.getPlayerState === "function") {
      isPlaying = ytPlayer.getPlayerState() === YT.PlayerState.PLAYING;
    } else if (isSoundCloud && scReady && scWidget) {
      // Rely on events
    } else if (creativeVideo) {
      // Check if there is an error first
      if (creativeVideo.error) {
        isPlaying = false;
      } else {
        // Relaxed check for starting playback
        // readyState 1 = HAVE_METADATA, 2 = HAVE_CURRENT_DATA, 3 = HAVE_FUTURE_DATA, 4 = HAVE_ENOUGH_DATA
        // During initial start, readyState might be 1 (HAVE_METADATA)
        isPlaying = !creativeVideo.paused && !creativeVideo.ended && (creativeVideo.currentTime > 0 || creativeVideo.readyState >= 1);
      }
    } else if (creativeAudio) {
      if (creativeAudio.error) {
        isPlaying = false;
      } else {
        isPlaying = !creativeAudio.paused && !creativeAudio.ended && (creativeAudio.currentTime > 0 || creativeAudio.readyState >= 1);
      }
    }

    if (!isPlaying) {
      // If we are tracking but not playing, check for errors
      // Don't override fatal error messages from the error handler
      if (!fatalError) {
        if (creativeVideo && creativeVideo.error) {
          suspendTracking("paused"); // Error handler will provide better message
        } else {
          suspendTracking("paused");
        }
      }
      return;
    }

    if (lastTick === null) {
      lastTick = timestamp;
    }
    const delta = (timestamp - lastTick) / 1000;
    lastTick = timestamp;
    elapsedSeconds += delta;
    if (isBanner && elapsedSeconds >= BANNER_MAX_SECONDS) {
      elapsedSeconds = BANNER_MAX_SECONDS;
      updateDisplays();
      enableClaimIfReady();
      suspendTracking("ended");
      if (statusMessage) {
        statusMessage.textContent = "Banner max watch time (90s) reached. You can claim your rewards.";
        statusMessage.className = "small text-success";
      }
      playBtn.disabled = true;
      return;
    }
    updateDisplays();
    enableClaimIfReady();
    rafId = requestAnimationFrame(tick);
  };

  const beginTracking = (context = "auto") => {
    if (!isActive || tracking || !canEngage) {
      return;
    }
    if (isBanner && elapsedSeconds >= BANNER_MAX_SECONDS) {
      elapsedSeconds = BANNER_MAX_SECONDS;
      updateDisplays();
      enableClaimIfReady();
      playBtn.disabled = true;
      return;
    }
    tracking = true;
    lastTick = null;
    playBtn.disabled = true;
    pauseBtn.disabled = false;
    resetBtn.disabled = false;
    if (elapsedSeconds < minSeconds) {
      claimBtn.disabled = true;
    }
    statusMessage.textContent =
      context === "youtube"
        ? "Tracking video playback…"
        : context === "soundcloud"
          ? "Tracking audio playback…"
          : "Tracking engagement…";
    statusMessage.className = "small text-info";
    rafId = requestAnimationFrame(tick);
  };

  const suspendTracking = (reason = "paused") => {
    tracking = false;
    if (rafId) {
      cancelAnimationFrame(rafId);
      rafId = null;
    }
    lastTick = null;

    if (["paused", "reset", "claimed", "ended"].includes(reason)) {
      ytRequestedPlay = false;
      scRequestedPlay = false;
    }

    switch (reason) {
      case "ended":
        statusMessage.textContent = "Playback finished. You can claim your rewards.";
        statusMessage.className = "small text-success";
        enableClaimIfReady();
        // Auto-claim if minimum seconds reached
        if (elapsedSeconds >= minSeconds && !claimed && canEngage && canRecord) {
          claimBtn.click(); // Trigger auto-claim
        }
        break;
      case "paused":
        statusMessage.textContent = "Playback paused. Resume to continue earning.";
        statusMessage.className = "small text-muted";
        break;
      case "claimed":
        statusMessage.textContent = "Rewards claimed successfully.";
        statusMessage.className = "small text-success";
        break;
      case "reset":
        statusMessage.textContent = "";
        statusMessage.className = "small text-muted";
        break;
      default:
        statusMessage.textContent = "Tracking stopped.";
        statusMessage.className = "small text-muted";
        break;
    }

    if (elapsedSeconds < minSeconds) {
      claimBtn.disabled = true;
    }

    if (isActive) {
      playBtn.disabled = false;
    }
    pauseBtn.disabled = true;
  };

  const loadYouTubeAPI = () => {
    if (window.YT && typeof window.YT.Player === "function") {
      return Promise.resolve(window.YT);
    }
    if (ytApiPromise) {
      return ytApiPromise;
    }

    ytApiPromise = new Promise((resolve, reject) => {
      const previousReady = window.onYouTubeIframeAPIReady;
      window.onYouTubeIframeAPIReady = () => {
        if (typeof previousReady === "function") {
          previousReady();
        }
        resolve(window.YT);
      };

      const script = document.createElement("script");
      script.src = "https://www.youtube.com/iframe_api";
      script.async = true;
      script.onerror = () => {
        reject(new Error("Failed to load YouTube IFrame API"));
      };
      document.head.appendChild(script);
    });

    return ytApiPromise;
  };

  const handleYouTubeStateChange = (event) => {
    if (!event || typeof YT === "undefined") {
      return;
    }
    switch (event.data) {
      case YT.PlayerState.PLAYING:
        beginTracking("youtube");
        break;
      case YT.PlayerState.PAUSED:
        suspendTracking("paused");
        break;
      case YT.PlayerState.ENDED:
        suspendTracking("ended");
        break;
      case YT.PlayerState.CUED:
      case YT.PlayerState.BUFFERING:
        // Optional: can handle buffering if needed, but for now we just keep tracking
        break;
      case -1: // unstarted
      default:
        // If it stops for any other reason, suspend tracking safely
        if (tracking && event.data !== YT.PlayerState.PLAYING) {
           suspendTracking("paused");
        }
        break;
    }
  };

  const ensureYouTubePlayer = () => {
    if (!youtubeEnabled) {
      return Promise.resolve();
    }
    if (ytPlayer && ytReady) {
      return Promise.resolve();
    }
    if (ytInitPromise) {
      return ytInitPromise;
    }

    ytInitPromise = loadYouTubeAPI()
      .then(() => new Promise((resolve, reject) => {
        ytPlayer = new YT.Player("youtubeAdPlayer", {
          videoId: youtubeVideoId,
          playerVars: {
            playsinline: 1,
            rel: 0,
            modestbranding: 1,
            origin: window.location.origin
          },
          events: {
            onReady: () => {
              ytReady = true;
              playBtn.disabled = !isActive;
              if (totalDurationDisplay && ytPlayer && typeof ytPlayer.getDuration === "function") {
                const duration = ytPlayer.getDuration();
                if (Number.isFinite(duration) && duration > 0) {
                  totalDurationDisplay.textContent = formatTime(duration);
                }
              }
              resolve();
              if (ytRequestedPlay) {
                ytPlayer.playVideo();
              }
            },
            onStateChange: handleYouTubeStateChange,
            onError: (event) => {
              console.error("YouTube player error", event);
              statusMessage.textContent = "Unable to play the ad video right now.";
              statusMessage.className = "small text-danger";
              reject(new Error("YouTube player error"));
            }
          }
        });
      }))
      .catch((err) => {
        ytInitPromise = null;
        youtubeEnabled = false;
        recalcPlaybackSupport();
        installYoutubeFallback();
        return Promise.reject(err);
      });

    return ytInitPromise;
  };

  const pauseYouTube = () => {
    if (youtubeEnabled && ytPlayer && typeof ytPlayer.pauseVideo === "function") {
      ytPlayer.pauseVideo();
    }
  };

  const loadSoundCloudAPI = () => {
    if (window.SC && window.SC.Widget) {
      return Promise.resolve(window.SC);
    }
    if (scApiPromise) {
      return scApiPromise;
    }
    scApiPromise = new Promise((resolve, reject) => {
      const existingScript = document.querySelector('script[src="https://w.soundcloud.com/player/api.js"]');
      if (existingScript) {
        existingScript.addEventListener("load", () => resolve(window.SC), { once: true });
        existingScript.addEventListener("error", () => reject(new Error("Failed to load SoundCloud Widget API")), {
          once: true
        });
        return;
      }
      const script = document.createElement("script");
      script.src = "https://w.soundcloud.com/player/api.js";
      script.async = true;
      script.onload = () => resolve(window.SC);
      script.onerror = () => reject(new Error("Failed to load SoundCloud Widget API"));
      document.body.appendChild(script);
    });
    return scApiPromise;
  };

  const updateSoundCloudDuration = () => {
    if (!scWidget || !scReady || !totalDurationDisplay || typeof scWidget.getDuration !== "function") {
      return;
    }
    scWidget.getDuration((ms) => {
      if (Number.isFinite(ms) && ms > 0) {
        totalDurationDisplay.textContent = formatTime(ms / 1000);
      }
    });
  };

  const ensureSoundCloudWidget = () => {
    if (!soundcloudEnabled || !soundcloudFrame) {
      return Promise.resolve();
    }
    if (scWidget && scReady) {
      return Promise.resolve();
    }
    if (scInitPromise) {
      return scInitPromise;
    }
    scInitPromise = loadSoundCloudAPI()
      .then((SC) => new Promise((resolve, reject) => {
        try {
          scWidget = SC.Widget(soundcloudFrame);
        } catch (err) {
          reject(err);
          return;
        }
        const handleReady = () => {
          scReady = true;
          soundcloudEnabled = true;
          recalcPlaybackSupport();
          if (typeof scWidget.unbind === "function") {
            scWidget.unbind(SC.Widget.Events.READY, handleReady);
          }
          playBtn.disabled = !isActive || !canEngage;
          updateSoundCloudDuration();
          scWidget.getPosition((ms) => {
            soundcloudPositionSeconds = Number(ms || 0) / 1000;
            if (currentTimeDisplay) {
              currentTimeDisplay.textContent = formatTime(soundcloudPositionSeconds);
            }
          });
          scWidget.bind(SC.Widget.Events.PLAY, () => beginTracking("soundcloud"));
          scWidget.bind(SC.Widget.Events.PAUSE, () => suspendTracking("paused"));
          scWidget.bind(SC.Widget.Events.FINISH, () => suspendTracking("ended"));
          scWidget.bind(SC.Widget.Events.PLAY_PROGRESS, (data) => {
            const positionMs = data?.currentPosition || 0;
            soundcloudPositionSeconds = positionMs / 1000;
            if (currentTimeDisplay) {
              currentTimeDisplay.textContent = formatTime(soundcloudPositionSeconds);
            }
          });
          resolve();
        };
        scWidget.bind(SC.Widget.Events.READY, handleReady);
      }))
      .catch((err) => {
        scInitPromise = null;
        soundcloudEnabled = false;
        recalcPlaybackSupport();
        return Promise.reject(err);
      });
    return scInitPromise;
  };

  const pauseSoundCloud = () => {
    if (soundcloudEnabled && scWidget && scReady && typeof scWidget.pause === "function") {
      scWidget.pause();
    }
  };

  const attemptPlaybackStart = async () => {
    if (!isActive) {
      return;
    }
    if (!canEngage) {
      statusMessage.textContent = "⚠️ You cannot engage with your own campaign.";
      statusMessage.className = "small text-warning";
      return;
    }

    if (youtubeEnabled) {
      ytRequestedPlay = true;
      try {
        await ensureYouTubePlayer();
        if (ytPlayer && typeof ytPlayer.playVideo === "function") {
          ytPlayer.playVideo();
        }
      } catch (err) {
        console.error(err);
        if (!youtubeEnabled && embedSrc) {
          statusMessage.textContent = "⚠️ Unable to load the YouTube player automatically. Use the embedded video above.";
          statusMessage.className = "small text-warning";
        } else {
          statusMessage.textContent = "Unable to start the video. Please try again.";
          statusMessage.className = "small text-danger";
        }
        playBtn.disabled = false;
        pauseBtn.disabled = true;
        return;
      }
    }

    if (soundcloudEnabled) {
      scRequestedPlay = true;
      try {
        await ensureSoundCloudWidget();
        if (scWidget && typeof scWidget.play === "function") {
          scWidget.play();
        }
      } catch (err) {
        console.error(err);
        statusMessage.textContent =
          "⚠️ Unable to start the SoundCloud player automatically. Use the embedded controls above.";
        statusMessage.className = "small text-warning";
        playBtn.disabled = false;
        pauseBtn.disabled = true;
        return;
      }
    }

    if (creativeVideo) {
      try {
        // Ensure the video has a source if it's missing or stopped
        if (!creativeVideo.src && embedSrc && embedMode === 'video') {
           creativeVideo.src = embedSrc;
        }
        
        // Mute video to allow autoplay if it's blocked by the browser
        creativeVideo.muted = true;
        creativeVideo.playsInline = true;
        
        await creativeVideo.play();
        
        // After successful autoplay, try to unmute for better experience
        try {
          creativeVideo.muted = false;
        } catch (e) {
          // If unmute fails, keep it muted and show message
          if (statusMessage) {
            statusMessage.textContent = "🔊 Video is muted. Click the video to unmute.";
            statusMessage.className = "small text-info";
          }
        }
      } catch (err) {
        console.warn("Video playback error or autoplay prevented", err);
        if (err.name === 'NotSupportedError' || err.message.includes('decode')) {
           statusMessage.textContent = "⚠️ Media format not supported or metadata error.";
        } else {
           statusMessage.textContent = "Click play on the video to start engagement.";
        }
        statusMessage.className = "small text-warning";
      }
    }

    if (creativeAudio) {
      try {
        if (!creativeAudio.src && embedSrc && embedMode === 'audio') {
           creativeAudio.src = embedSrc;
        }
        await creativeAudio.play();
      } catch (err) {
        console.warn("Audio autoplay prevented", err);
        statusMessage.textContent = "Click play on the audio to start engagement.";
        statusMessage.className = "small text-warning";
      }
    }

    if (!supportsPlaybackEvents) {
      beginTracking("manual");
    }
  };

  if (creativeVideo) {
    // Add click handler to unmute video when user clicks on it
    creativeVideo.addEventListener("click", () => {
      if (creativeVideo.muted) {
        creativeVideo.muted = false;
        if (statusMessage) {
          statusMessage.textContent = "🔊 Video unmuted.";
          statusMessage.className = "small text-success";
        }
      }
    }, { passive: true });
    
    creativeVideo.addEventListener("loadedmetadata", () => {
      if (totalDurationDisplay && Number.isFinite(creativeVideo.duration)) {
        totalDurationDisplay.textContent = formatTime(creativeVideo.duration);
      }
    }, { passive: true });
    creativeVideo.addEventListener("timeupdate", () => {
      if (currentTimeDisplay && !youtubeEnabled) {
        currentTimeDisplay.textContent = formatTime(creativeVideo.currentTime || 0);
      }
    }, { passive: true });
    
    // Prevent direct play until custom play button is clicked
    creativeVideo.addEventListener("play", (e) => {
      if (!tracking) {
        // Allow play but start tracking immediately
        beginTracking("video");
      }
    }, { passive: true });
    
    creativeVideo.addEventListener("pause", () => suspendTracking("paused"), { passive: true });
    creativeVideo.addEventListener("ended", () => suspendTracking("ended"), { passive: true });
    creativeVideo.addEventListener("error", (e) => {
      const error = creativeVideo.error;
      let msg = "⚠️ Video playback error.";
      if (error) {
        switch (error.code) {
          case 1: msg = "⚠️ Playback aborted by user."; break;
          case 2: msg = "⚠️ Network error while loading video."; break;
          case 3: msg = "⚠️ Video decoding failed (Metadata/Format error)."; break;
          case 4: msg = "⚠️ Video format not supported (MEDIA_ERR_SRC_NOT_SUPPORTED)."; break;
        }
      }
      console.error("Video playback error details:", {
        code: error?.code,
        message: error?.message,
        src: creativeVideo.src,
        currentTime: creativeVideo.currentTime,
        readyState: creativeVideo.readyState
      });
      suspendTracking("paused");
      statusMessage.textContent = msg + " Engagement tracking suspended.";
      statusMessage.className = "small text-danger";
      
      // FATAL: stop the play button if this is a resource error
      if (error && (error.code === 3 || error.code === 4)) {
        fatalError = true;
        playBtn.disabled = true;
        statusMessage.textContent = "❌ Fatal Media Error: This video file is incompatible or corrupted.";
      }
    }, { passive: true });
    creativeVideo.addEventListener("stalled", () => {
       // If video stalls, we should ideally pause tracking to be fair
       if (tracking) {
         suspendTracking("paused");
         statusMessage.textContent = "⚠️ Video stalled. Tracking will resume when playback continues.";
       }
    }, { passive: true });
    
    // Skip prevention: prevent seeking
    let lastVideoTime = 0;
    creativeVideo.addEventListener("seeking", (e) => {
      if (!tracking) {
        e.preventDefault();
        creativeVideo.currentTime = 0;
        return false;
      }
      // Prevent seeking backward or forward
      const currentTime = creativeVideo.currentTime;
      if (Math.abs(currentTime - lastVideoTime) > 0.5) {
        // If seeking to start (0), reset elapsed seconds and AIA points
        if (currentTime === 0) {
          elapsedSeconds = 0;
          if (elapsedSecondsDisplay) {
            elapsedSecondsDisplay.textContent = "0";
          }
          if (projectedAiaDisplay) {
            projectedAiaDisplay.textContent = "0";
          }
          statusMessage.textContent = "ℹ️ Playback reset to start - elapsed time and AIA points reset.";
          statusMessage.className = "small text-info";
          lastVideoTime = 0;
          return;
        }
        // User tried to seek elsewhere, revert to last valid position
        creativeVideo.currentTime = lastVideoTime;
        statusMessage.textContent = "⚠️ Skipping is not allowed during ad playback.";
        statusMessage.className = "small text-warning";
      }
    }, { passive: false });
    creativeVideo.addEventListener("timeupdate", () => {
      lastVideoTime = creativeVideo.currentTime;
    }, { passive: true });
  }

  if (creativeAudio) {
    creativeAudio.addEventListener("loadedmetadata", () => {
      if (totalDurationDisplay && Number.isFinite(creativeAudio.duration)) {
        totalDurationDisplay.textContent = formatTime(creativeAudio.duration);
      }
    }, { passive: true });
    creativeAudio.addEventListener("timeupdate", () => {
      if (currentTimeDisplay) {
        currentTimeDisplay.textContent = formatTime(creativeAudio.currentTime || 0);
      }
    }, { passive: true });
    
    // Prevent direct play until custom play button is clicked
    creativeAudio.addEventListener("play", (e) => {
      if (!tracking) {
        // Allow play but start tracking immediately
        beginTracking("audio");
      }
    }, { passive: true });
    
    creativeAudio.addEventListener("pause", () => suspendTracking("paused"), { passive: true });
    creativeAudio.addEventListener("ended", () => suspendTracking("ended"), { passive: true });
    creativeAudio.addEventListener("error", () => {
      console.error("Audio playback error");
      suspendTracking("paused");
      statusMessage.textContent = "⚠️ Audio playback error. Engagement tracking suspended.";
      statusMessage.className = "small text-danger";
    }, { passive: true });
    creativeAudio.addEventListener("stalled", () => {
       if (tracking) {
         suspendTracking("paused");
         statusMessage.textContent = "⚠️ Audio stalled. Tracking will resume when playback continues.";
       }
    }, { passive: true });
    
    // Skip prevention: prevent seeking
    let lastAudioTime = 0;
    creativeAudio.addEventListener("seeking", (e) => {
      if (!tracking) {
        e.preventDefault();
        creativeAudio.currentTime = 0;
        return false;
      }
      // Prevent seeking backward or forward
      const currentTime = creativeAudio.currentTime;
      if (Math.abs(currentTime - lastAudioTime) > 0.5) {
        // If seeking to start (0), reset elapsed seconds and AIA points
        if (currentTime === 0) {
          elapsedSeconds = 0;
          if (elapsedSecondsDisplay) {
            elapsedSecondsDisplay.textContent = "0";
          }
          if (projectedAiaDisplay) {
            projectedAiaDisplay.textContent = "0";
          }
          statusMessage.textContent = "ℹ️ Playback reset to start - elapsed time and AIA points reset.";
          statusMessage.className = "small text-info";
          lastAudioTime = 0;
          return;
        }
        // User tried to seek elsewhere, revert to last valid position
        creativeAudio.currentTime = lastAudioTime;
        statusMessage.textContent = "⚠️ Skipping is not allowed during ad playback.";
        statusMessage.className = "small text-warning";
      }
    }, { passive: false });
    creativeAudio.addEventListener("timeupdate", () => {
      lastAudioTime = creativeAudio.currentTime;
    }, { passive: true });
  }

  if (youtubeEnabled) {
    ensureYouTubePlayer().catch((err) => {
      console.error(err);
    });
  } else if (initialYouTube && embedSrc) {
    youtubeEnabled = false;
    recalcPlaybackSupport();
    installYoutubeFallback();
  }

  if (soundcloudEnabled) {
    ensureSoundCloudWidget().catch((err) => {
      console.error(err);
    });
  }

  if (isBanner && totalDurationDisplay) {
    totalDurationDisplay.textContent = formatTime(BANNER_MAX_SECONDS);
  }

  const handlePlayRequest = async () => {
    if (!isActive) {
      statusMessage.textContent = "⚠️ This campaign is currently inactive.";
      statusMessage.className = "small text-warning";
      return;
    }
    if (!canEngage) {
      statusMessage.textContent = "⚠️ You cannot engage with your own campaign.";
      statusMessage.className = "small text-warning";
      return;
    }

    claimed = false;
    statusMessage.textContent = "Starting engagement…";
    statusMessage.className = "small text-info";

    // Remove blur and overlay when play is clicked
    if (creativeVideo) {
      creativeVideo.classList.remove('ad-blur');
      creativeVideo.classList.add('playing');
    }
    const videoOverlay = document.getElementById('adVideoOverlay');
    if (videoOverlay) {
      videoOverlay.classList.add('hidden');
    }

    if (creativeAudio) {
      creativeAudio.classList.remove('ad-blur');
      creativeAudio.classList.add('playing');
    }
    const audioOverlay = document.getElementById('adAudioOverlay');
    if (audioOverlay) {
      audioOverlay.classList.add('hidden');
    }

    // Start tracking after calling play to ensure it actually started
    const mediaType = youtubeEnabled ? "youtube" : (soundcloudEnabled ? "soundcloud" : (creativeVideo ? "video" : "audio"));
    
    await attemptPlaybackStart();
    
    // Start tracking immediately for native video/audio elements
    // Don't rely solely on play event listeners which might not fire reliably
    if (creativeVideo || creativeAudio) {
      if (!tracking) {
        beginTracking(creativeVideo ? "video" : "audio");
      }
    }
    // If it's YouTube/SoundCloud, they have their own state change listeners
    // If it's something else that doesn't support events, only then manually start
    else if (!supportsPlaybackEvents) {
      beginTracking("manual");
    }
  };

  playBtn.addEventListener("click", (event) => {
    event.preventDefault();
    if (!canEngage) {
      statusMessage.textContent = "⚠️ You cannot engage with your own campaign.";
      statusMessage.className = "small text-warning";
      return;
    }
    handlePlayRequest();
  });

  pauseBtn.addEventListener("click", () => {
    if (!isActive) {
      return;
    }
    pauseYouTube();
    pauseSoundCloud();
    if (creativeVideo) {
      creativeVideo.pause();
    }
    if (creativeAudio) {
      creativeAudio.pause();
    }
    suspendTracking("paused");
  }, { passive: true });

  resetBtn.addEventListener("click", () => {
    suspendTracking("reset");
    elapsedSeconds = 0;
    claimed = false;
    fatalError = false; // Clear fatal error flag on reset
    updateDisplays();
    claimBtn.disabled = true;
    resetBtn.disabled = true;
    playBtn.disabled = !isActive || !canEngage;

    pauseYouTube();
    pauseSoundCloud();
    if (creativeVideo) {
      creativeVideo.pause();
      creativeVideo.currentTime = 0;
    }
    if (creativeAudio) {
      creativeAudio.pause();
      creativeAudio.currentTime = 0;
    }
    if (soundcloudEnabled && scWidget && scReady && typeof scWidget.seekTo === "function") {
      scWidget.seekTo(0);
      soundcloudPositionSeconds = 0;
      if (currentTimeDisplay) {
        currentTimeDisplay.textContent = formatTime(0);
      }
    }
  });

  claimBtn.addEventListener("click", async () => {
    if (!isActive || claimed || !canEngage) {
      return;
    }
    if (!canRecord) {
      statusMessage.textContent = "⚠️ Recording is unavailable for this campaign.";
      statusMessage.className = "small text-warning";
      return;
    }
    if (elapsedSeconds < minSeconds) {
      statusMessage.textContent = `⏳ Stay engaged for at least ${minSeconds}s to claim rewards.`;
      statusMessage.className = "small text-warning";
      return;
    }

    if (creativeAudio && !creativeAudio.paused) {
      creativeAudio.pause();
    }
    pauseSoundCloud();

    claimed = true;
    suspendTracking("claimed");
    statusMessage.textContent = "Submitting engagement...";
    statusMessage.className = "small text-info";

    const rawSecondsPayload = Math.max(minSeconds, Math.round(elapsedSeconds));
    const secondsPayload = isBanner ? Math.min(BANNER_MAX_SECONDS, rawSecondsPayload) : rawSecondsPayload;

    try {
      const response = await fetch(recordUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken || ""
        },
        credentials: "include",
        body: JSON.stringify({
          seconds_viewed: secondsPayload,
          embed_mode: embedMode,
          reward_mode: rewardMode,
          campaign_id: campaignId
        })
      });

      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Failed to record engagement");
      }

      const reward = result.reward || {};
      const userTotals = result.user_totals || {};
      const aiaPoints = result.aia_points || 0;

      const lines = [
        `✅ Engagement recorded for <strong>${campaignTitle}</strong>.`,
        `Rewards: McCC <strong>${(reward.mccc || 0).toFixed(6)}</strong>,`,
        `FUEL <strong>${(reward.fuel || 0).toFixed(6)}</strong>,`,
        `GAS <strong>${(reward.gas || 0).toFixed(6)}</strong>.`,
        `AIA earned: <strong>${aiaPoints.toFixed(2)}</strong>.`,
      ];

      if (userTotals.aia_points !== undefined) {
        lines.push(` Total AIA: <strong>${(userTotals.aia_points || 0).toFixed(2)}</strong>.`);
      }
      if (result.block) {
        const blockIndex = result.block.index ?? result.block.id ?? "?";
        const blockHash = result.block.hash ? String(result.block.hash).slice(0, 12) + "…" : null;
        lines.push(` Block: <strong>#${blockIndex}</strong>${blockHash ? ` (${blockHash})` : ""}.`);
      }
      statusMessage.innerHTML = lines.join(" ");
      statusMessage.className = "small text-success";
      enableClaimIfReady();
      resetBtn.disabled = false;
      refreshMetrics(result);
    } catch (err) {
      console.error(err);
      claimed = false;
      enableClaimIfReady();
      statusMessage.textContent = `❌ ${err.message || "Could not record engagement."}`;
      statusMessage.className = "small text-danger";
    }
  });

  updateDisplays();
  claimBtn.disabled = true;
  resetBtn.disabled = true;
  playBtn.disabled = !isActive || !canEngage;
  pauseBtn.disabled = true;

  if (!isActive) {
    statusMessage.textContent = "⚠️ This campaign is currently inactive.";
    statusMessage.className = "small text-warning";
  } else if (!canEngage) {
    statusMessage.textContent = "⚠️ You cannot engage with your own campaign.";
    statusMessage.className = "small text-warning";
  }

  const applyText = (el, value) => {
    if (!el) {
      return;
    }
    el.textContent = value;
  };

  const pick = (...values) => {
    for (const value of values) {
      if (value !== undefined && value !== null) {
        return value;
      }
    }
    return undefined;
  };

  const refreshMetrics = (payload) => {
    const campaign = payload?.campaign;
    if (campaign) {
      if (totalViewsDisplay && campaign.total_views !== undefined) {
        applyText(totalViewsDisplay, campaign.total_views);
      }
      if (budgetRemainingDisplay && campaign.budget_remaining_fmt) {
        applyText(budgetRemainingDisplay, campaign.budget_remaining_fmt);
      }
      const totals = campaign.totals || {};
      if (campaignSecondsDisplay && totals.seconds_viewed_fmt) {
        applyText(campaignSecondsDisplay, totals.seconds_viewed_fmt);
      }
      if (campaignAiaDisplay && totals.aia_points_fmt) {
        applyText(campaignAiaDisplay, totals.aia_points_fmt);
      }
      const rewards = totals.viewer_rewards || totals.rewards || {};
      if (campaignRewardMcccDisplay && rewards.mccc_fmt) {
        applyText(campaignRewardMcccDisplay, rewards.mccc_fmt);
      }
      if (campaignRewardFuelDisplay && rewards.fuel_fmt) {
        applyText(campaignRewardFuelDisplay, rewards.fuel_fmt);
      }
      if (campaignRewardGasDisplay && rewards.gas_fmt) {
        applyText(campaignRewardGasDisplay, rewards.gas_fmt);
      }
    }

    const userTotals = payload?.user_totals;
    if (userTotals) {
      if (userSecondsDisplay) {
        applyText(
          userSecondsDisplay,
          pick(
            userTotals.seconds_viewed_fmt,
            userTotals.seconds_viewed?.toFixed?.(2),
            Number(userTotals.seconds_viewed || 0).toFixed(2)
          )
        );
      }
      if (userAiaDisplay) {
        applyText(
          userAiaDisplay,
          pick(
            userTotals.aia_points_fmt,
            userTotals.aia_points?.toFixed?.(2),
            Number(userTotals.aia_points || 0).toFixed(2)
          )
        );
      }
      const rewards = userTotals.rewards || {};
      if (userMcccDisplay) {
        applyText(userMcccDisplay, pick(rewards.mccc_fmt, Number(rewards.mccc || 0).toFixed(6)));
      }
      if (userFuelDisplay) {
        applyText(userFuelDisplay, pick(rewards.fuel_fmt, Number(rewards.fuel || 0).toFixed(6)));
      }
      if (userGasDisplay) {
        applyText(userGasDisplay, pick(rewards.gas_fmt, Number(rewards.gas || 0).toFixed(6)));
      }
    }
  };

  // Rating functionality
  const rateAdBtn = document.getElementById("rateAdBtn");
  if (rateAdBtn) {
    rateAdBtn.addEventListener("click", function() {
      showRatingToast();
    });
  }

  function showToast(message, type = 'info') {
    // Create toast container if it doesn't exist
    let toastContainer = document.getElementById('toastContainer');
    if (!toastContainer) {
      toastContainer = document.createElement('div');
      toastContainer.id = 'toastContainer';
      toastContainer.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 9999;
        pointer-events: none;
      `;
      document.body.appendChild(toastContainer);
    }

    // Create toast element
    const toast = document.createElement('div');
    toast.style.cssText = `
      background: ${type === 'success' ? 'linear-gradient(135deg, #28a745, #20c997)' : 
                   type === 'error' ? 'linear-gradient(135deg, #dc3545, #fd7e14)' : 
                   type === 'warning' ? 'linear-gradient(135deg, #ffc107, #fd7e14)' :
                   'linear-gradient(135deg, #007bff, #6f42c1)'};
      color: white;
      padding: 15px 20px;
      border-radius: 8px;
      margin-bottom: 10px;
      box-shadow: 0 4px 12px rgba(0,0,0,0.3);
      max-width: 350px;
      animation: slideIn 0.3s ease-out;
      pointer-events: auto;
      cursor: pointer;
    `;
    
    toast.innerHTML = message;
    
    // Add animation
    const style = document.createElement('style');
    if (!document.getElementById('toastAnimations')) {
      style.id = 'toastAnimations';
      style.textContent = `
        @keyframes slideIn {
          from { transform: translateX(100%); opacity: 0; }
          to { transform: translateX(0); opacity: 1; }
        }
        @keyframes slideOut {
          from { transform: translateX(0); opacity: 1; }
          to { transform: translateX(100%); opacity: 0; }
        }
      `;
      document.head.appendChild(style);
    }
    
    toastContainer.appendChild(toast);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
      toast.style.animation = 'slideOut 0.3s ease-out';
      setTimeout(() => {
        if (toast.parentNode) {
          toast.parentNode.removeChild(toast);
        }
      }, 300);
    }, 5000);
    
    // Click to dismiss
    toast.addEventListener('click', () => {
      toast.style.animation = 'slideOut 0.3s ease-out';
      setTimeout(() => {
        if (toast.parentNode) {
          toast.parentNode.removeChild(toast);
        }
      }, 300);
    });
  }

  function showRatingToast() {
    // Create rating interface as toast
    let toastContainer = document.getElementById('toastContainer');
    if (!toastContainer) {
      toastContainer = document.createElement('div');
      toastContainer.id = 'toastContainer';
      toastContainer.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 9999;
        pointer-events: none;
      `;
      document.body.appendChild(toastContainer);
    }

    const ratingToast = document.createElement('div');
    ratingToast.style.cssText = `
      background: linear-gradient(135deg, #1a1a1a, #2d2d2d);
      color: white;
      padding: 20px;
      border-radius: 12px;
      margin-bottom: 10px;
      box-shadow: 0 8px 24px rgba(0,0,0,0.4);
      max-width: 400px;
      border: 1px solid rgba(255, 102, 0, 0.3);
      pointer-events: auto;
      animation: slideIn 0.3s ease-out;
    `;
    
    ratingToast.innerHTML = `
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px;">
        <h6 style="margin: 0; color: #ffd700;">⭐ Rate Campaign: ${campaignTitle}</h6>
        <span id="closeRatingToast" style="cursor: pointer; font-size: 18px; opacity: 0.7;">×</span>
      </div>
      <div style="margin-bottom: 15px;">
        <div style="margin-bottom: 8px; font-size: 14px;">Your Rating (1-5 stars):</div>
        <div class="star-rating" style="display: flex; gap: 8px; justify-content: center; margin: 10px 0;">
          ${[1,2,3,4,5].map(i => `<span class="star" data-rating="${i}" style="font-size: 24px; cursor: pointer; transition: all 0.2s; opacity: 0.3;">⭐</span>`).join('')}
        </div>
        <input type="hidden" id="ratingValue" value="0">
      </div>
      <div style="margin-bottom: 15px;">
        <textarea id="ratingComment" placeholder="Share your thoughts about this campaign..." 
                  style="width: 100%; min-height: 60px; background: rgba(0,0,0,0.3); border: 1px solid rgba(255,102,0,0.3); color: white; padding: 8px; border-radius: 4px; resize: vertical;"></textarea>
      </div>
      <div style="display: flex; gap: 10px;">
        <button id="submitRating" style="flex: 1; background: linear-gradient(135deg, #007bff, #6f42c1); color: white; border: none; padding: 8px 16px; border-radius: 6px; cursor: pointer;">Submit Rating</button>
        <button id="cancelRating" style="flex: 1; background: #6c757d; color: white; border: none; padding: 8px 16px; border-radius: 6px; cursor: pointer;">Cancel</button>
      </div>
    `;
    
    // Add star rating functionality
    const stars = ratingToast.querySelectorAll('.star');
    const ratingValue = ratingToast.querySelector('#ratingValue');
    
    stars.forEach(star => {
      star.addEventListener('click', function() {
        const rating = parseInt(this.dataset.rating);
        ratingValue.value = rating;
        updateStarDisplay(rating);
      });
      
      star.addEventListener('mouseenter', function() {
        const rating = parseInt(this.dataset.rating);
        updateStarDisplay(rating);
      });
    });

    ratingToast.querySelector('.star-rating').addEventListener('mouseleave', function() {
      updateStarDisplay(parseInt(ratingValue.value));
    });

    function updateStarDisplay(rating) {
      stars.forEach((star, index) => {
        star.style.opacity = index < rating ? '1' : '0.3';
        star.style.transform = index < rating ? 'scale(1.2)' : 'scale(1)';
      });
    }

    // Submit rating
    ratingToast.querySelector('#submitRating').addEventListener('click', async function() {
      const rating = parseInt(ratingValue.value);
      const comment = ratingToast.querySelector('#ratingComment').value.trim();

      if (!rating || rating < 1 || rating > 5) {
        showToast('Please select a rating between 1 and 5 stars', 'warning');
        return;
      }

      try {
        const response = await fetch(`/advertising/rate/${campaignId}`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken
          },
          body: JSON.stringify({
            rating: rating,
            comment: comment
          })
        });

        const data = await response.json();

        if (data.success) {
          showToast(`✅ Rating submitted successfully! Average: ${data.average_rating}★`, 'success');
          ratingToast.remove();
          // Update button to show current rating
          rateAdBtn.innerHTML = `⭐ Rated (${data.average_rating}★)`;
          rateAdBtn.classList.remove('btn-outline-warning');
          rateAdBtn.classList.add('btn-warning');
        } else {
          showToast(data.error || 'Failed to submit rating', 'error');
        }
      } catch (error) {
        console.error('Error submitting rating:', error);
        showToast('Failed to submit rating. Please try again.', 'error');
      }
    });

    // Cancel rating
    ratingToast.querySelector('#cancelRating').addEventListener('click', function() {
      ratingToast.remove();
    });

    // Close rating toast (× button)
    ratingToast.querySelector('#closeRatingToast').addEventListener('click', function() {
      ratingToast.remove();
    });

    toastContainer.appendChild(ratingToast);
  }

  // Load existing rating on page load
  async function loadExistingRating() {
    try {
      const response = await fetch(`/advertising/ratings/${campaignId}`);
      const data = await response.json();
      
      if (data.total_ratings > 0) {
        rateAdBtn.innerHTML = `⭐ Rated (${data.average_rating}★)`;
        rateAdBtn.classList.remove('btn-outline-warning');
        rateAdBtn.classList.add('btn-warning');
        rateAdBtn.title = `${data.total_ratings} rating${data.total_ratings > 1 ? 's' : ''} - ${data.average_rating} average`;
      }
    } catch (error) {
      console.error('Error loading ratings:', error);
    }
  }

  // Load rating when page loads
  if (rateAdBtn) {
    loadExistingRating();
  }
})();
