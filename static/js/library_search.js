document.addEventListener("DOMContentLoaded", () => {
  console.log("🔍 Library search script loaded");

  /* ============================================================
     🔍 SEARCH + FILTER LOGIC
  ============================================================ */
  const searchInput = document.querySelector("input[name='search_query']");
  const container = document.querySelector("#library-container");
  const form = document.getElementById("librarySearchForm");
  
  console.log("🔍 Search input found:", !!searchInput);
  console.log("🔍 Container found:", !!container);
  console.log("🔍 Form found:", !!form);
  
  if (searchInput && container) {
    const tracks = Array.from(container.querySelectorAll(".track"));
    console.log("🔍 Tracks found:", tracks.length);
    const normalize = (v) => (v || "").toLowerCase();

    // Debounced server-side fetch
    let searchTimeout = null;
    const DEBOUNCE_MS = 300;

    const fetchServerResults = (query) => {
      const filterBy = document.querySelector("select[name='filter_by']")?.value || "";
      const trackType = document.querySelector("select[name='track_type']")?.value || "";
      const hasVideo = document.querySelector("select[name='has_video']")?.value || "";
      const subgenre = document.querySelector("select[name='subgenre']")?.value || "";
      const thermalState = document.querySelector("select[name='thermal_state']")?.value || "";
      const discovery = document.querySelector("input[name='discovery']")?.value || "";
      
      const params = new URLSearchParams();
      if (query) params.set('search_query', query);
      if (filterBy) params.set('filter_by', filterBy);
      if (trackType) params.set('track_type', trackType);
      if (hasVideo) params.set('has_video', hasVideo);
      if (subgenre) params.set('subgenre', subgenre);
      if (thermalState) params.set('thermal_state', thermalState);
      if (discovery) params.set('discovery', discovery);
      
      const url = `/library?${params.toString()}`;
      console.log("🔍 Fetching server results:", url);

      fetch(url)
        .then(r => {
          if (!r.ok) throw new Error(`Server error ${r.status}`);
          return r.text();
        })
        .then(html => {
          const parser = new DOMParser();
          const doc = parser.parseFromString(html, 'text/html');
          const newContainer = doc.querySelector("#library-container");
          if (newContainer && container) {
            container.innerHTML = newContainer.innerHTML;
            // Rebind events if needed (simple re-initialize)
            initSearch();
          }
        })
        .catch(err => {
          console.warn("🔍 Server fetch failed, falling back to client-side:", err);
          // Fallback to client-side filtering
          filterTracksClientOnly(query);
        });
    };

    const filterTracksClientOnly = (query) => {
      const selectedFilter = document.querySelector("select[name='filter_by']")?.value;
      const typeFilter = document.querySelector("select[name='track_type']")?.value;
      const videoFilter = document.querySelector("select[name='has_video']")?.value;
      const subgenreFilter = document.querySelector("select[name='subgenre']")?.value;

      let visibleCount = 0;
      tracks.forEach((track) => {
        const text = normalize(track.textContent);
        let visible = !query || text.includes(query);

        // Additional filtering based on selected filter
        if (visible && selectedFilter && query) {
          // For specific column filtering, we'd need to target specific elements
          // For now, the general text search should work
        }

        if (visible && typeFilter) {
          visible = text.includes(normalize(typeFilter));
        }

        if (visible && videoFilter) {
          if (videoFilter === "video") {
            visible = text.includes("🎥") || text.includes("Video");
          } else if (videoFilter === "novideo") {
            visible = text.includes("🎵") || text.includes("Waveform");
          }
        }

        if (visible && subgenreFilter) {
          visible = text.includes(normalize(subgenreFilter));
        }

        track.style.display = visible ? "" : "none";
        if (visible) visibleCount++;
      });
      
      console.log(`🔍 Client-side: Showing ${visibleCount} of ${tracks.length} tracks`);
    };

    const filterTracks = () => {
      const query = normalize(searchInput.value.trim());
      const subgenre = document.querySelector("select[name='subgenre']")?.value || "";
      const typeFilter = document.querySelector("select[name='track_type']")?.value || "";
      const videoFilter = document.querySelector("select[name='has_video']")?.value || "";
      const thermalState = document.querySelector("select[name='thermal_state']")?.value || "";
      const discovery = document.querySelector("input[name='discovery']")?.value || "";
      console.log("🔍 Filtering for query:", query);

      // Debounced server fetch
      clearTimeout(searchTimeout);
      if (query || subgenre || typeFilter || videoFilter || thermalState || discovery) {
        searchTimeout = setTimeout(() => fetchServerResults(query), DEBOUNCE_MS);
      } else {
        // Empty query: reload full page to reset pagination
        window.location.href = "/library";
      }
    };

    const initSearch = () => {
      searchInput?.addEventListener("input", filterTracks);
      document.querySelectorAll("select").forEach((sel) =>
        sel.addEventListener("change", filterTracks)
      );
    };

    initSearch();
    
    // Initial filter in case there's a pre-filled search
    const initialQuery = normalize(searchInput.value.trim());
    if (initialQuery) {
      filterTracksClientOnly(initialQuery);
    }
  } else {
    console.log("🔍 Library search initialization failed - missing elements");
  }
});
