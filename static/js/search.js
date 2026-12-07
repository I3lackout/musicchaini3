/**
 * MusicChain Universe Search - MusicChain-MODE ON!
 * Real-time, instant-search across all 50+ pages, tracks, creators, blocks, and tokens.
 */
document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("searchForm");
  const input = document.getElementById("searchInput");
  const clearBtn = document.getElementById("clearSearchBtn");
  const spinner = document.getElementById("searchSpinner");
  const searchIcon = document.getElementById("searchIcon");
  const activeCategoryInput = document.getElementById("activeCategoryInput");
  const tabsNav = document.getElementById("searchTabsNav");
  const tabPills = tabsNav ? tabsNav.querySelectorAll(".tab-pill") : [];
  const trendingChips = document.getElementById("trendingChips");
  const queryFeedback = document.getElementById("queryFeedback");
  const benchmarkEl = document.getElementById("searchBenchmark");
  const zeroBox = document.getElementById("zeroResultsBox");
  const zeroQueryEl = document.getElementById("zeroQuery");

  let debounceTimer = null;
  let currentController = null;
  let activeCategory = activeCategoryInput ? activeCategoryInput.value || "all" : "all";
  const clientSearchCache = new Map();

  // Section references
  const sections = {
    portals: document.getElementById("section-portals"),
    tracks: document.getElementById("section-tracks"),
    users: document.getElementById("section-users"),
    genres: document.getElementById("section-genres"),
    pages: document.getElementById("section-pages"),
    blockchain: document.getElementById("section-blockchain"),
    economics: document.getElementById("section-economics"),
    ads: document.getElementById("section-ads"),
    live: document.getElementById("section-live"),
    trades: document.getElementById("section-trades"),
    playlists: document.getElementById("section-playlists"),
    faq: document.getElementById("section-faq")
  };

  // Grid references
  const grids = {
    portals: document.getElementById("portalsGrid"),
    tracks: document.getElementById("tracksGrid"),
    users: document.getElementById("usersGrid"),
    genres: document.getElementById("genresGrid"),
    pages: document.getElementById("pagesGrid"),
    blockchain: document.getElementById("blockchainGrid"),
    economics: document.getElementById("economicsGrid"),
    ads: document.getElementById("adsGrid"),
    live: document.getElementById("liveGrid"),
    trades: document.getElementById("tradesGrid"),
    playlists: document.getElementById("playlistsGrid"),
    faq: document.getElementById("faqGrid")
  };

  // =========================================================================
  // 1. Tab Switching Function
  // =========================================================================
  function setCategory(cat, triggerFetch = false) {
    activeCategory = cat || "all";
    if (activeCategoryInput) {
      activeCategoryInput.value = activeCategory;
    }

    tabPills.forEach(pill => {
      if (pill.dataset.cat === activeCategory) {
        pill.classList.add("is-active");
      } else {
        pill.classList.remove("is-active");
      }
    });

    applyCategoryVisibility();

    // Update URL query state
    updateUrlState(input.value.trim(), activeCategory);

    if (triggerFetch) {
      triggerSearch(input.value.trim());
    }
  }

  function applyCategoryVisibility() {
    Object.keys(sections).forEach(secKey => {
      const sec = sections[secKey];
      if (!sec) return;

      const grid = grids[secKey];
      const hasItems = grid && grid.children.length > 0;

      if (!hasItems) {
        sec.classList.add("is-hidden");
        return;
      }

      if (activeCategory === "all") {
        sec.classList.remove("is-hidden");
      } else if (activeCategory === "live" && secKey === "live") {
        sec.classList.remove("is-hidden");
      } else if (activeCategory === secKey) {
        sec.classList.remove("is-hidden");
      } else {
        sec.classList.add("is-hidden");
      }
    });

    updateZeroStateVisibility();
  }

  function updateZeroStateVisibility() {
    if (!zeroBox) return;
    const q = input.value.trim();
    if (!q) {
      zeroBox.classList.add("is-hidden");
      return;
    }

    let anyVisible = false;
    Object.keys(sections).forEach(k => {
      const sec = sections[k];
      if (sec && !sec.classList.contains("is-hidden")) {
        anyVisible = true;
      }
    });

    if (anyVisible) {
      zeroBox.classList.add("is-hidden");
    } else {
      zeroBox.classList.remove("is-hidden");
      if (zeroQueryEl) zeroQueryEl.textContent = q;
    }
  }

  tabPills.forEach(pill => {
    pill.addEventListener("click", () => {
      setCategory(pill.dataset.cat, false);
    });
  });

  // =========================================================================
  // 2. Clear Button & Input Handlers
  // =========================================================================
  if (clearBtn) {
    clearBtn.addEventListener("click", () => {
      input.value = "";
      clearBtn.classList.add("is-hidden");
      input.focus();
      triggerSearch("");
    });
  }

  if (input) {
    input.addEventListener("input", () => {
      const val = input.value;
      if (clearBtn) {
        if (val.length > 0) {
          clearBtn.classList.remove("is-hidden");
        } else {
          clearBtn.classList.add("is-hidden");
        }
      }

      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        triggerSearch(input.value.trim());
      }, 120);
    });

    // Disable full page reload on enter if live search works
    if (form) {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        triggerSearch(input.value.trim());
      });
    }
  }

  // =========================================================================
  // 3. Trending Suggestion Chips
  // =========================================================================
  if (trendingChips) {
    trendingChips.addEventListener("click", (e) => {
      const btn = e.target.closest(".trend-chip");
      if (!btn) return;
      const query = btn.dataset.query;
      if (!query) return;

      input.value = query;
      if (clearBtn) clearBtn.classList.remove("is-hidden");
      setCategory("all", false);
      triggerSearch(query);
    });
  }

  // =========================================================================
  // 4. Keyboard Shortcuts (/ to search, ESC to clear)
  // =========================================================================
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && document.activeElement !== input) {
      e.preventDefault();
      input.focus();
      input.select();
    } else if (e.key === "Escape" && document.activeElement === input) {
      input.value = "";
      if (clearBtn) clearBtn.classList.add("is-hidden");
      triggerSearch("");
    }
  });

  // =========================================================================
  // 5. Asynchronous Search Engine Trigger
  // =========================================================================
  function triggerSearch(query) {
    if (currentController) {
      currentController.abort();
    }

    const cleanQuery = (query || "").trim();
    const cacheKey = `${cleanQuery.toLowerCase()}___${activeCategory}`;

    if (clientSearchCache.has(cacheKey)) {
      const cached = clientSearchCache.get(cacheKey);
      updateUrlState(cleanQuery, activeCategory);
      renderLiveResults(cached);
      return;
    }

    currentController = new AbortController();

    if (spinner) spinner.classList.remove("is-hidden");
    if (searchIcon) searchIcon.classList.add("is-hidden");

    updateUrlState(cleanQuery, activeCategory);

    const apiUrl = `/api/search?q=${encodeURIComponent(cleanQuery)}&category=${encodeURIComponent(activeCategory)}&format=json`;

    fetch(apiUrl, {
      signal: currentController.signal,
      headers: {
        "Accept": "application/json",
        "X-Requested-With": "XMLHttpRequest"
      }
    })
    .then(res => {
      if (!res.ok) throw new Error("Search network error");
      return res.json();
    })
    .then(data => {
      clientSearchCache.set(cacheKey, data);
      renderLiveResults(data);
    })
    .catch(err => {
      if (err.name === "AbortError") return;
      console.warn("Live search error:", err);
    })
    .finally(() => {
      if (spinner) spinner.classList.add("is-hidden");
      if (searchIcon) searchIcon.classList.remove("is-hidden");
    });
  }

  function updateUrlState(query, cat) {
    try {
      const url = new URL(window.location);
      if (query) {
        url.searchParams.set("q", query);
      } else {
        url.searchParams.delete("q");
      }
      if (cat && cat !== "all") {
        url.searchParams.set("category", cat);
      } else {
        url.searchParams.delete("category");
      }
      window.history.replaceState({}, "", url.toString());
    } catch (e) {
      // Ignore
    }
  }

  // =========================================================================
  // 6. Dynamic Result Cards Rendering
  // =========================================================================
  function renderLiveResults(data) {
    const q = data.query || "";
    const counts = data.counts || {};

    // Update query feedback
    if (queryFeedback) {
      if (q) {
        queryFeedback.innerHTML = `✨ Showing results for <strong class="neon-gold-inline">"${escapeHtml(q)}"</strong>`;
      } else {
        queryFeedback.innerHTML = `✨ Exploring the MusicChain universe`;
      }
    }

    if (benchmarkEl && data.elapsed_ms !== undefined) {
      benchmarkEl.textContent = `⚡ ${counts.all || 0} results in ${data.elapsed_ms}ms`;
    }

    // Update Category Counters
    updateCountBadge("all", counts.all);
    updateCountBadge("tracks", counts.tracks);
    updateCountBadge("users", counts.users);
    updateCountBadge("genres", counts.genres);
    updateCountBadge("pages", counts.pages);
    updateCountBadge("blockchain", counts.blockchain);
    updateCountBadge("economics", counts.economics);
    updateCountBadge("ads", counts.ads);
    updateCountBadge("live", counts.live_sessions);
    updateCountBadge("trades", counts.trades);
    updateCountBadge("playlists", counts.playlists);
    updateCountBadge("faq", counts.faq);

    // Render individual grids
    renderPortals(data.portals || []);
    renderTracks(data.tracks || []);
    renderUsers(data.users || []);
    renderGenres(data.genres || []);
    renderPages(data.pages || []);
    renderBlockchain(data.blockchain || []);
    renderEconomics(data.economics || []);
    renderAds(data.ads || []);
    renderLive(data.live_sessions || []);
    renderTrades(data.trades || []);
    renderPlaylists(data.playlists || []);
    renderFaq(data.faq || []);

    applyCategoryVisibility();
  }

  function updateCountBadge(catKey, countVal) {
    const el = document.getElementById(`count-${catKey}`);
    if (el) {
      el.textContent = countVal || 0;
    }
  }

  // Render Functions
  function renderPortals(items) {
    if (!grids.portals) return;
    grids.portals.innerHTML = items.map(p => `
      <a href="${escapeHtml(p.link)}" class="portal-card">
        <span class="portal-card-icon">${escapeHtml(p.icon || '🧭')}</span>
        <div class="portal-card-body">
          <span class="portal-card-label">${escapeHtml(p.label)}</span>
          ${p.description ? `<span class="portal-card-desc">${escapeHtml(p.description)}</span>` : ''}
        </div>
        <span class="portal-arrow">→</span>
      </a>
    `).join("");
  }

  function renderTracks(items) {
    if (!grids.tracks) return;
    const badge = document.getElementById("tracksTotalBadge");
    if (badge) badge.textContent = items.length;

    grids.tracks.innerHTML = items.map((t, idx) => {
      const coverSrc = (t.track_image_filename && t.track_image_filename !== 'default_cover.jpg' && !t.track_image_filename.startsWith('img/'))
        ? '/static/uploads/' + escapeHtml(t.track_image_filename)
        : '/static/img/default_cover.jpg';
      return `
      <div class="track-card">
        <div class="track-card-cover">
          <img src="${coverSrc}"
               class="track-cover-img"
               loading="eager"
               fetchpriority="high"
               decoding="async"
               alt="${escapeHtml(t.title)}"
               onerror="this.onerror=null;this.src='/static/img/default_cover.jpg';" />
          <a href="${escapeHtml(t.url)}" class="track-play-overlay" title="Play ${escapeHtml(t.title)}">▶</a>
          ${t.duration && t.duration !== '0:00' ? `<span class="track-duration-pill">${escapeHtml(t.duration)}</span>` : ''}
        </div>
        <div class="track-card-content">
          <h3 class="track-title-text">
            <a href="${escapeHtml(t.url)}" class="track-title-link">${escapeHtml(t.title)}</a>
          </h3>
          <div class="track-submeta">
            <span class="track-artist">${escapeHtml(t.artistname)}</span>
            <span class="track-meta-separator">•</span>
            <a href="/user/${encodeURIComponent(t.username)}" class="track-uploader">@${escapeHtml(t.username)}</a>
          </div>
          <div class="track-tags-row">
            <a href="/library?genre=${encodeURIComponent(t.genre)}" class="genre-tag-pill">🏷️ ${escapeHtml(t.genre)}</a>
            ${t.bpm ? `<span class="bpm-tag-pill">⚡ ${t.bpm} BPM</span>` : ''}
          </div>
          <div class="track-stats-row">
            <span title="Listenings">🎧 ${t.listenings || 0}</span>
            <span title="Likes">💎 ${t.like_count || 0}</span>
            <span title="Boosts">🔁 ${t.boost_count || 0}</span>
            <span title="Downloads">⬇️ ${t.downloads_count || 0}</span>
          </div>
        </div>
      </div>
    `;
    }).join("");
  }

  function renderUsers(items) {
    if (!grids.users) return;
    const badge = document.getElementById("usersTotalBadge");
    if (badge) badge.textContent = items.length;

    grids.users.innerHTML = items.map((u, idx) => {
      const avatarSrc = (u.profile_pic && !u.profile_pic.startsWith('img/'))
        ? '/static/uploads/' + escapeHtml(u.profile_pic)
        : '/static/img/default_profile.png';
      return `
      <div class="user-card-pro">
        <div class="user-avatar-wrap">
          <img src="${avatarSrc}"
               class="user-avatar-img"
               loading="eager"
               fetchpriority="high"
               decoding="async"
               alt="${escapeHtml(u.username)}"
               onerror="this.onerror=null;this.src='/static/img/default_profile.png';" />
          <span class="tier-pill tier-${escapeHtml((u.tier || 'iron').toLowerCase())}">${escapeHtml(u.tier || 'Iron')}</span>
        </div>
        <div class="user-body">
          <h3 class="user-name-title">
            <a href="${escapeHtml(u.url)}" class="user-name-link">
              ${escapeHtml(u.username)}
              ${u.name && u.name !== u.username ? `<small class="user-displayname">(${escapeHtml(u.name)})</small>` : ''}
            </a>
          </h3>
          ${u.country || u.town ? `<div class="user-location">📍 ${escapeHtml(u.town || '')}${u.town && u.country ? ', ' : ''}${escapeHtml(u.country || '')}</div>` : ''}
          ${u.bio ? `<p class="user-bio-snippet">${escapeHtml(u.bio)}</p>` : ''}
          <div class="user-stats-bar">
            <span>🎵 ${u.total_uploads || 0} uploads</span>
            <span>🪙 ${u.mccc_balance || 0} McCC</span>
          </div>
          <a href="${escapeHtml(u.url)}" class="user-cta-btn">View Profile →</a>
        </div>
      </div>
    `;
    }).join("");
  }

  function renderGenres(items) {
    if (!grids.genres) return;
    grids.genres.innerHTML = items.map(g => `
      <a href="${escapeHtml(g.url)}" class="genre-card">
        <span class="genre-card-icon">🎧</span>
        <div class="genre-card-info">
          <span class="genre-card-name">${escapeHtml(g.name)}</span>
          <span class="genre-card-count">${g.count} track${g.count !== 1 ? 's' : ''}</span>
        </div>
        <span class="genre-card-cta">Browse →</span>
      </a>
    `).join("");
  }

  function renderPages(items) {
    if (!grids.pages) return;
    grids.pages.innerHTML = items.map(p => `
      <a href="${escapeHtml(p.link)}" class="page-card">
        <div class="page-card-top">
          <span class="page-card-icon">${escapeHtml(p.icon || '🧭')}</span>
          <span class="page-category-tag">${escapeHtml(p.category || 'Tools')}</span>
        </div>
        <h3 class="page-card-label">${escapeHtml(p.label)}</h3>
        ${p.description ? `<p class="page-card-desc">${escapeHtml(p.description)}</p>` : ''}
        <span class="page-card-action">Open Page ↗</span>
      </a>
    `).join("");
  }

  function renderBlockchain(items) {
    if (!grids.blockchain) return;
    grids.blockchain.innerHTML = items.map(b => `
      <div class="block-card">
        <div class="block-card-header">
          <span class="block-badge block-badge-${escapeHtml((b.kind || 'block').toLowerCase())}">${escapeHtml(b.kind)}</span>
          <span class="block-tag">${escapeHtml(b.badge || '')}</span>
        </div>
        <h3 class="block-title">${escapeHtml(b.title)}</h3>
        ${b.hash ? `
          <div class="block-hash-box">
            <span class="hash-label">HASH:</span>
            <code class="block-hash-code" title="${escapeHtml(b.hash)}">${escapeHtml(b.hash_short || b.hash)}</code>
          </div>
        ` : ''}
        ${b.timestamp ? `<div class="block-timestamp">🕒 ${escapeHtml(b.timestamp)}</div>` : ''}
        <a href="${escapeHtml(b.url)}" class="block-link-btn">Inspect in Explorer →</a>
      </div>
    `).join("");
  }

  function renderEconomics(items) {
    if (!grids.economics) return;
    grids.economics.innerHTML = items.map(e => `
      <div class="econ-card">
        <div class="econ-card-header">
          <span class="econ-symbol">${escapeHtml(e.symbol || '')}</span>
          <span class="econ-category-pill">${escapeHtml(e.category || '')}</span>
        </div>
        <h3 class="econ-title">${escapeHtml(e.title)}</h3>
        <p class="econ-desc">${escapeHtml(e.description)}</p>
        <a href="${escapeHtml(e.cta_url)}" class="econ-cta-btn">${escapeHtml(e.cta_label || 'Open')} →</a>
      </div>
    `).join("");
  }

  function renderAds(items) {
    if (!grids.ads) return;
    const badge = document.getElementById("adsTotalBadge");
    if (badge) badge.textContent = items.length;

    grids.ads.innerHTML = items.map((ad, idx) => `
      <div class="ad-card-pro">
        <div class="ad-image-preview">
          <img src="${escapeHtml(ad.image_url || '/static/img/default_ad.jpg')}"
               class="ad-preview-img"
               loading="eager"
               fetchpriority="high"
               decoding="async"
               alt="${escapeHtml(ad.title)}"
               onerror="this.onerror=null;this.src='/static/img/default_ad.jpg';" />
          ${ad.reward_mccc ? `<span class="ad-reward-pill">🪙 +${ad.reward_mccc.toFixed(6)} McCC</span>` : ''}
        </div>
        <div class="ad-body">
          <h3 class="ad-title">${escapeHtml(ad.title)}</h3>
          <p class="ad-sponsor">Sponsor: <span class="neon-gold-inline">${escapeHtml(ad.advertiser)}</span></p>
          <div class="ad-meta-stats">
            <span>👁️ ${ad.total_views || 0} views</span>
            ${ad.created_at ? `<span>📅 ${escapeHtml(ad.created_at)}</span>` : ''}
          </div>
          <a href="${escapeHtml(ad.url)}" class="ad-watch-btn">Watch & Earn Rewards →</a>
        </div>
      </div>
    `).join("");
  }

  function renderLive(items) {
    if (!grids.live) return;
    const badge = document.getElementById("liveTotalBadge");
    if (badge) badge.textContent = items.length;

    grids.live.innerHTML = items.map(s => `
      <div class="live-card">
        <div class="live-card-top">
          ${s.is_active ? `
            <span class="pulse-live-badge"><span class="red-dot"></span> LIVE NOW</span>
          ` : `
            <span class="archived-badge">ARCHIVED</span>
          `}
          <span class="viewers-badge">👥 ${s.viewers_count || 0} viewers</span>
        </div>
        <h3 class="live-title">${escapeHtml(s.title)}</h3>
        <p class="live-host">Host: <a href="/user/${encodeURIComponent(s.host_username)}" class="neon-orange-link">@${escapeHtml(s.host_username)}</a></p>
        ${s.start_time ? `<div class="live-time">Started: ${escapeHtml(s.start_time)}</div>` : ''}
        <a href="${escapeHtml(s.url)}" class="live-cta-btn">Join Live Room →</a>
      </div>
    `).join("");
  }

  function renderTrades(items) {
    if (!grids.trades) return;
    grids.trades.innerHTML = items.map(t => `
      <div class="trade-card">
        <div class="trade-header">
          <span class="trade-id">Trade #${t.id}</span>
          <span class="trade-type-pill">${escapeHtml(t.trade_type || 'Exchange')}</span>
        </div>
        <div class="trade-parties">
          <span class="trade-party">@${escapeHtml(t.from_user)}</span>
          <span class="trade-arrow">➔</span>
          <span class="trade-party">@${escapeHtml(t.to_user)}</span>
        </div>
        <div class="trade-amount">Amount: <strong class="neon-gold-inline">${t.amount}</strong></div>
        ${t.created_at ? `<div class="trade-date">Date: ${escapeHtml(t.created_at)}</div>` : ''}
        <a href="${escapeHtml(t.url)}" class="trade-link">View in Market →</a>
      </div>
    `).join("");
  }

  function renderPlaylists(items) {
    if (!grids.playlists) return;
    grids.playlists.innerHTML = items.map(pl => `
      <div class="playlist-card">
        <div class="playlist-icon-wrap">📑</div>
        <div class="playlist-card-body">
          <h3 class="playlist-name">${escapeHtml(pl.name)}</h3>
          <p class="playlist-curator">Curated by <span class="neon-orange-link">@${escapeHtml(pl.creator_username)}</span></p>
          ${pl.description ? `<p class="playlist-desc">${escapeHtml(pl.description)}</p>` : ''}
          <div class="playlist-stats">
            <span>👁️ ${pl.hit_count || 0} views</span>
            <span>💎 ${pl.like_count || 0} likes</span>
          </div>
          <a href="${escapeHtml(pl.url)}" class="playlist-cta-btn">Open Playlist →</a>
        </div>
      </div>
    `).join("");
  }

  function renderFaq(items) {
    if (!grids.faq) return;
    grids.faq.innerHTML = items.map(f => `
      <div class="faq-card">
        <span class="faq-category-badge">${escapeHtml(f.category || 'General')}</span>
        <h3 class="faq-question">${escapeHtml(f.question)}</h3>
        <p class="faq-answer">${escapeHtml(f.answer)}</p>
        <a href="${escapeHtml(f.link)}" class="faq-link">Learn More / Open Feature →</a>
      </div>
    `).join("");
  }

  function escapeHtml(str) {
    if (!str) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }
});
