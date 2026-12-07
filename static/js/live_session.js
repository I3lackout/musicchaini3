document.addEventListener("DOMContentLoaded", () => {
  const stage = document.querySelector(".live-session-stage[data-live-session]");
  if (!stage) return;

  const sessionId = Number(stage.dataset.liveSession);
  if (!sessionId) return;

  const statusEl = stage.querySelector("[data-sia-status]");
  const viewerCountEl = stage.querySelector("[data-viewer-count]");
  const pointsEl = stage.querySelector("[data-sia-points]");
  const csrfToken =
    document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") ||
    document.querySelector('input[name="csrf_token"]')?.value;
  const watchUrl = stage.dataset.watchUrl || "";
  const watchEnabled = stage.dataset.watchEnabled === "1" && Boolean(watchUrl);
  const WATCH_CHUNK_SECONDS = 20;

  const defaultHeaders = { "Content-Type": "application/json" };
  if (csrfToken) {
    defaultHeaders["X-CSRFToken"] = csrfToken;
  }

  const cooldowns = new Map();

  const setStatus = (message, variant = "info") => {
    if (!statusEl) return;
    statusEl.textContent = message;
    statusEl.dataset.variant = variant;
  };

  const request = (url, payload = {}, options = {}) =>
    fetch(url, {
      method: "POST",
      headers: defaultHeaders,
      body: JSON.stringify(payload),
      ...options,
    }).then(async (response) => {
      let data = {};
      try {
        data = await response.json();
      } catch (err) {
        // ignore parsing error, will fall back to empty object
      }
      if (!response.ok) {
        const error = new Error(data.error || "Request failed.");
        error.data = data;
        throw error;
      }
      return data;
    });

  // Economics tracking
  let economicsInterval = null;
  let userJoined = false;
  
  // Store current user balances for client-side validation
  let currentUserBalances = {
    mccc: 0,
    fuel: 0,
    gas: 0
  };

  // SIA interaction costs (matching backend)
  const SIA_COSTS = {
    love: { mccc: 0.00034, fuel: 0.0060, gas: 0.0021 },
    boost: { mccc: 0.00105, fuel: 0.0125, gas: 0.0042 },
    tip: { mccc: 0.00330, fuel: 0.0220, gas: 0.0095 }
  };

  const checkSIABalance = (action) => {
    const costs = SIA_COSTS[action];
    if (!costs) return true; // Unknown action, allow server to validate
    
    console.log(`Checking balance for ${action}:`, {
      costs: costs,
      currentBalances: currentUserBalances
    });
    
    const hasEnoughMccc = currentUserBalances.mccc >= costs.mccc;
    const hasEnoughFuel = currentUserBalances.fuel >= costs.fuel;
    const hasEnoughGas = currentUserBalances.gas >= costs.gas;
    
    console.log(`Balance check results:`, {
      hasEnoughMccc,
      hasEnoughFuel,
      hasEnoughGas,
      mcccCheck: `${currentUserBalances.mccc} >= ${costs.mccc}`,
      fuelCheck: `${currentUserBalances.fuel} >= ${costs.fuel}`,
      gasCheck: `${currentUserBalances.gas} >= ${costs.gas}`
    });
    
    if (!hasEnoughMccc) {
      setStatus(`❌ Not enough MCCC! Need ${costs.mccc.toFixed(6)}, have ${currentUserBalances.mccc.toFixed(6)}`, "error");
      return false;
    }
    
    if (!hasEnoughFuel) {
      setStatus(`❌ Not enough FUEL! Need ${costs.fuel.toFixed(6)}, have ${currentUserBalances.fuel.toFixed(6)}`, "error");
      return false;
    }
    
    if (!hasEnoughGas) {
      setStatus(`❌ Not enough GAS! Need ${costs.gas.toFixed(6)}, have ${currentUserBalances.gas.toFixed(6)}`, "error");
      return false;
    }
    
    return true;
  };

  const updateEconomicsDisplay = (data) => {
    const economicsTracker = document.getElementById('economics-tracker');
    if (!economicsTracker) return;
    
    // Update session economics
    const economics = data.economics || {};
    const activeViewersEl = document.getElementById('active-viewers-count');
    const totalGeneratedEl = document.getElementById('total-generated');
    const fuelRateEl = document.getElementById('fuel-rate');
    const gasRateEl = document.getElementById('gas-rate');
    
    if (activeViewersEl) {
      activeViewersEl.textContent = economics.current_viewers || 0;
    }
    
    if (totalGeneratedEl) {
      const mccc = Number(economics.total_mccc_generated || 0);
      const fuel = Number(economics.total_fuel_generated || 0);
      const gas = Number(economics.total_gas_generated || 0);
      totalGeneratedEl.textContent = `💎 ${mccc.toFixed(6)} · ⛽ ${fuel.toFixed(6)} · 🛢️ ${gas.toFixed(6)}`;
    }
    
    const rates = economics.viewer_rates_per_min || {};
    if (fuelRateEl) {
      const fuel = rates.fuel ?? economics.avg_fuel_rate ?? 0;
      fuelRateEl.textContent = `⛽ ${Number(fuel).toFixed(6)}/min`;
    }
    
    if (gasRateEl) {
      const gas = rates.gas ?? economics.avg_gas_rate ?? 0;
      gasRateEl.textContent = `🛢️ ${Number(gas).toFixed(6)}/min`;
    }
    
    // Update user resources if available
    const userResources = data.user_resources;
    if (userResources) {
      // Store current user balances for client-side validation
      // Note: We need to get actual user balances, not just consumed amounts
      // For now, we'll use the economics data if available, otherwise fetch separately
      if (data.user_balances) {
        currentUserBalances = {
          mccc: data.user_balances.mccc || 0,
          fuel: data.user_balances.fuel || 0,
          gas: data.user_balances.gas || 0
        };
      }
      
      const userResourcesSection = document.getElementById('user-resources-section');
      if (userResourcesSection) {
        userResourcesSection.style.display = 'block';
        
        const userMcccEl = document.getElementById('user-mccc-spent');
        const userFuelEl = document.getElementById('user-fuel-used');
        const userGasEl = document.getElementById('user-gas-used');
        const userTimeEl = document.getElementById('user-session-time');
        
        if (userMcccEl) {
          const mccc = userResources.total_mccc_consumed ?? userResources.accumulated_mccc ?? 0;
          userMcccEl.textContent = `💎 ${Number(mccc).toFixed(6)}`;
        }
        
        if (userFuelEl) {
          const fuel = userResources.total_fuel_consumed ?? Math.abs(userResources.accumulated_fuel || 0);
          userFuelEl.textContent = `⛽ ${Number(fuel).toFixed(6)}`;
        }
        
        if (userGasEl) {
          const gas = userResources.total_gas_consumed ?? userResources.accumulated_gas ?? 0;
          userGasEl.textContent = `🛢️ ${Number(gas).toFixed(6)}`;
        }
        
        if (userTimeEl) {
          const secs = userResources.session_duration_seconds ?? userResources.total_watch_time ?? 0;
          const minutes = Math.floor(secs / 60);
          const seconds = Math.floor(secs % 60);
          userTimeEl.textContent = `⏱️ ${minutes}:${seconds.toString().padStart(2, '0')}`;
        }
      }
    }
    
    // Update status indicator
    const statusIndicator = document.getElementById('status-indicator');
    const statusText = document.getElementById('status-text');
    
    if (statusIndicator && statusText) {
      statusIndicator.className = 'status-indicator active';
      statusText.textContent = 'Economics tracking active';
    }
  };
  
  const fetchEconomicsData = () => {
    if (!userJoined) return;
    
    // Use the same authentication as other API calls
    fetch(`/api/live_session/${sessionId}/economics`, {
      method: 'GET',
      headers: defaultHeaders,
      credentials: 'same-origin' // Include cookies for authentication
    })
    .then(response => response.json())
    .then(data => {
      if (data.success) {
        console.log('Economics API response:', data);
        console.log('User balances from API:', data.user_balances);
        updateEconomicsDisplay(data);
      } else {
        console.error('Economics API returned error:', data);
      }
    })
    .catch(error => {
      console.error('Error fetching economics data:', error);
      const statusText = document.getElementById('status-text');
      if (statusText) {
        statusText.textContent = 'Economics data unavailable';
      }
    });
  };
  
  const startEconomicsTracking = () => {
    userJoined = true;
    fetchEconomicsData(); // Initial fetch
    economicsInterval = setInterval(fetchEconomicsData, 5000); // Update every 5 seconds
  };
  
  const stopEconomicsTracking = () => {
    userJoined = false;
    if (economicsInterval) {
      clearInterval(economicsInterval);
      economicsInterval = null;
    }
  };

  const updateViewerCount = (value) => {
    if (!viewerCountEl) return;
    viewerCountEl.textContent = String(value ?? 0);
  };

  const updatePoints = (delta) => {
    if (!pointsEl) return;
    const current = parseFloat(pointsEl.textContent || "0") || 0;
    const next = current + (Number(delta) || 0);
    pointsEl.textContent = next.toFixed(2);
  };

  const buttons = stage.querySelectorAll("[data-sia-action]");
  buttons.forEach((button) => {
    button.addEventListener("click", () => {
      const action = button.dataset.siaAction;
      const cooldownSeconds = Number(button.dataset.cooldown || "12");
      const now = Date.now();
      const reusableAt = cooldowns.get(action) || 0;

      if (reusableAt > now) {
        const waitMs = reusableAt - now;
        setStatus(`Please wait ${Math.ceil(waitMs / 1000)}s before sending ${action} again.`, "warning");
        return;
      }

      // Check client-side balance first
      if (!checkSIABalance(action)) {
        return; // Balance check failed, error message already shown
      }

      button.disabled = true;
      console.log(`🎯 Sending SIA: action=${action}, session=${sessionId}`);
      request(`/live-session/${sessionId}/sia`, { action })
        .then((data) => {
          console.log(`✅ SIA response:`, data);
          setStatus(`✅ ${data.label || action} sent!`, "success");
          updateViewerCount(data.viewers_count);
          updatePoints(data.points);

          if (data.rewards?.viewer) {
            const { viewer } = data.rewards;
            setStatus(
              `✅ ${data.label || action} sent! Viewer Δ: 💎 ${viewer.mccc?.toFixed(6) ?? 0}, ⛽ ${viewer.fuel?.toFixed(6) ?? 0}, 🛢️ ${viewer.gas?.toFixed(6) ?? 0}`,
              "success"
            );
          }

          const cooldownMs = cooldownSeconds * 1000;
          cooldowns.set(action, Date.now() + cooldownMs);
          setTimeout(() => {
            button.disabled = false;
          }, cooldownMs);
        })
        .catch((error) => {
          const message = error?.data?.error || error.message || "Unable to send interaction.";
          setStatus(`⚠️ ${message}`, "warning");
          button.disabled = false;
        });
    });
  });

  let tracking = false;
  let lastTick = null;
  let accumulatedSeconds = 0;
  let lastSubmittedSeconds = 0;

  const sendWatchDelta = (force = false) => {
    if (!watchEnabled) return;
    const delta = accumulatedSeconds - lastSubmittedSeconds;
    if (delta <= 0.5 && !force) {
      return;
    }

    lastSubmittedSeconds = accumulatedSeconds;
    const payloadObj = { seconds: delta };
    if (force) {
      payloadObj.flush = true;
    }
    const payload = JSON.stringify(payloadObj);

    if (force && navigator.sendBeacon) {
      const blob = new Blob([payload], { type: "application/json" });
      navigator.sendBeacon(watchUrl, blob);
      return;
    }

    fetch(watchUrl, {
      method: "POST",
      headers: defaultHeaders,
      body: payload,
    }).catch(() => {
      lastSubmittedSeconds -= delta;
    });
  };

  const stopTracking = (options = {}) => {
    if (!tracking) return;
    tracking = false;
    lastTick = null;
    if (options.flush !== false) {
      sendWatchDelta(options.force || false);
    }
  };

  const tick = (timestamp) => {
    if (!tracking) return;
    if (lastTick === null) {
      lastTick = timestamp;
    }
    const delta = (timestamp - lastTick) / 1000;
    lastTick = timestamp;
    accumulatedSeconds += delta;
    if (accumulatedSeconds - lastSubmittedSeconds >= WATCH_CHUNK_SECONDS) {
      sendWatchDelta();
    }
    requestAnimationFrame(tick);
  };

  const startTracking = () => {
    if (!watchEnabled || tracking) return;
    tracking = true;
    lastTick = null;
    requestAnimationFrame(tick);
  };

  request(`/api/live_session/${sessionId}/viewer/join`)
    .then((data) => {
      if (data.success) {
        updateViewerCount(data.viewers_count);
        startTracking();
        
        // Start economics tracking if available
        if (data.resource_tracking) {
          startEconomicsTracking();
          console.log('Economics tracking started with rates:', {
            mccc: data.mccc_rate,
            fuel: data.fuel_rate,
            gas: data.gas_rate
          });
        }
      }
    })
    .catch((error) => {
      console.error('Failed to join session:', error);
    });

  const leaveSession = () => {
    stopTracking({ force: true });
    stopEconomicsTracking();
    
    fetch(`/api/live_session/${sessionId}/viewer/leave`, {
      method: "POST",
      headers: defaultHeaders,
      body: JSON.stringify({}),
      keepalive: true,
    })
    .then(response => response.json())
    .then(data => {
      if (data.success && data.resource_deltas) {
        console.log('Session economics settled:', data.resource_deltas);
        if (data.blockchain_block) {
          console.log('Resources settled on blockchain');
        }
      }
    })
    .catch((error) => {
      console.error('Error leaving session:', error);
    });
  };

  document.addEventListener("visibilitychange", () => {
    if (!watchEnabled) return;
    if (document.hidden) {
      stopTracking({ force: true });
      stopEconomicsTracking();
    } else {
      startTracking();
      if (userJoined) {
        startEconomicsTracking();
      }
    }
  });

  window.addEventListener("beforeunload", leaveSession);
});
