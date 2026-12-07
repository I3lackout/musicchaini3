(() => {
  const toggle = document.getElementById("kai4-toggle");
  const panel = document.getElementById("kai4-panel");
  const input = document.getElementById("kai4-query");
  const goBtn = document.getElementById("kai4-go");
  const chips = [...document.querySelectorAll(".kai4-chip")];

  if (!toggle || !panel || !input || !goBtn || chips.length === 0) return;

  let target = "stream"; // default

  // Update these with your actual route names
  const routes = {
    stream: "/stream",
    library: "/library", 
    live: "/live_session",
    ads: "/advertising",
    feed: "/feed",
    trading: "/trading_market"
  };

  function openPanel() {
    panel.hidden = false;
    toggle.setAttribute("aria-expanded", "true");
    setTimeout(() => input.focus(), 0);
  }

  function closePanel() {
    panel.hidden = true;
    toggle.setAttribute("aria-expanded", "false");
  }

  // Toggle panel
  toggle.addEventListener("click", () => {
    if (panel.hidden) openPanel(); 
    else closePanel();
  });

  // Close panel when clicking outside
  document.addEventListener("click", (e) => {
    if (!panel.hidden && !panel.contains(e.target) && e.target !== toggle) closePanel();
  });

  // Handle chip selection
  chips.forEach(btn => {
    btn.addEventListener("click", () => {
      chips.forEach(b => b.classList.remove("is-active"));
      btn.classList.add("is-active");
      target = btn.dataset.target || "stream";
      console.log(`KAI DOMINO #4: Target set to ${target}`);
    });
  });

  // WEB3 query grammar parsing
  function buildQueryParams(qRaw) {
    const q = (qRaw || "").trim();
    if (!q) return "";

    // @user  -> user=iThree
    // #tag   -> tag=minimal  
    // slug   -> slug=...
    // text   -> q=...
    if (q.startsWith("@")) return `?user=${encodeURIComponent(q.slice(1))}`;
    if (q.startsWith("#")) return `?tag=${encodeURIComponent(q.slice(1))}`;

    // Simple slug heuristic: no spaces + contains dash/underscore OR is alnum-ish
    const isSlug = !q.includes(" ") && /^[a-z0-9_-]{2,}$/i.test(q);
    if (isSlug) return `?slug=${encodeURIComponent(q)}`;

    return `?q=${encodeURIComponent(q)}`;
  }

  // Navigation function
  function go() {
    const base = routes[target] || "/stream";
    const qp = buildQueryParams(input.value);
    const url = `${base}${qp}`;
    console.log(`KAI DOMINO #4: Navigating to ${url}`);
    window.location.href = url;
  }

  // Go button and Enter key
  goBtn.addEventListener("click", go);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") go();
    if (e.key === "Escape") closePanel();
  });

  // Set initial active chip based on current page
  const currentPath = window.location.pathname;
  const pageTargets = {
    "/stream": "stream",
    "/library": "library", 
    "/live_session": "live",
    "/advertising": "ads",
    "/feed": "feed",
    "/trading_market": "trading"
  };
  
  const currentTarget = pageTargets[currentPath];
  if (currentTarget) {
    const activeChip = chips.find(chip => chip.dataset.target === currentTarget);
    if (activeChip) {
      activeChip.classList.add("is-active");
      target = currentTarget;
    }
  }

  console.log("KAI DOMINO #4: Initialized");
})();
