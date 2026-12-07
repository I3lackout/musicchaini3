document.addEventListener("DOMContentLoaded", () => {
  console.log("🔍 MusicChain search script loaded");

  // --- IX-ID Functionality ---
  let ixIdEnabled = false;
  let ixIdCounter = 1;
  
  const ixIdToggle = document.getElementById("ix_id_toggle");
  const ixIdHeader = document.querySelector(".ix-id-header");
  const ixIdCells = document.querySelectorAll(".ix-id-cell");
  
  if (ixIdToggle) {
    ixIdToggle.addEventListener("click", () => {
      ixIdEnabled = !ixIdEnabled;
      ixIdToggle.textContent = ixIdEnabled ? "IX-ID: ON" : "IX-ID: OFF";
      ixIdToggle.classList.toggle("active", ixIdEnabled);
      
      // Toggle IX-ID column visibility
      const ixIdColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
      ixIdColumn.forEach(cell => {
        cell.style.display = ixIdEnabled ? "" : "none";
      });
      
      // When enabling IX-ID, ensure all visible rows show their original IX-ID
      if (ixIdEnabled) {
        updateVisibleRowIxIds();
      }
      
      console.log("🔢 IX-ID mode:", ixIdEnabled ? "ENABLED" : "DISABLED");
    });
  }
  
  function updateIxIds() {
    // Get all rows and sort them by listened_at date (newest first)
    const allRows = Array.from(document.querySelectorAll(".TrackListenedClass tbody tr"));
    
    // Sort by listened_at date to get chronological order
    const sortedRows = allRows.slice().sort((a, b) => {
      const dateA = a.querySelector('td:nth-child(6)')?.textContent.trim(); // Listened At column (index 6)
      const dateB = b.querySelector('td:nth-child(6)')?.textContent.trim();
      return new Date(dateA) - new Date(dateB); // Ascending (newest first = 1)
    });
    
    // Assign IX-IDs based on chronological order to ALL rows
    sortedRows.forEach((row, index) => {
      const ixIdBadge = row.querySelector(".ix-id-badge");
      if (ixIdBadge) {
        const chronologicalId = index + 1;
        ixIdBadge.textContent = chronologicalId;
        row.setAttribute("data-ix-id", chronologicalId);
      }
    });
    
    console.log(`🔢 Updated IX-IDs for ${sortedRows.length} rows in chronological order`);
  }
  
  function updateVisibleRowIxIds() {
    const visibleRows = getTrackRows().filter(isRowVisible);

    // newest FIRST => badge 1 newest
    const sorted = visibleRows.slice().sort((a, b) => {
      const tsA = Number(a.dataset.ts || 0);
      const tsB = Number(b.dataset.ts || 0);
      // fallback if data-ts missing
      if (!tsA || !tsB) {
        const dateA = a.querySelector('td:nth-child(6)')?.textContent.trim();
        const dateB = b.querySelector('td:nth-child(6)')?.textContent.trim();
        return new Date(dateB) - new Date(dateA);
      }
      return tsB - tsA;
    });

    sorted.forEach((row, index) => {
      const badge = row.querySelector(".ix-id-badge");
      if (badge) {
        const displayId = index + 1;
        badge.textContent = displayId;

        // Update ONLY data-ix1-id for display, NEVER touch data-ix2-id
        row.dataset.ix1 = String(displayId);
        // Keep data-ix2-id and data-ix5 untouched
      }
    });

    console.log(`🔢 Updated IX badge for ${sorted.length} visible rows (newest = 1)`);
  }

  // Refresh table with all data via AJAX
  function refreshTableWithAllData() {
    const searchQuery = trackSearch ? trackSearch.value.trim() : '';
    const userFilterValue = userFilter ? userFilter.value : '';
    const timeFilterValue = timeFilter ? timeFilter.value : '';
    
    // Build URL with current filters
    const params = new URLSearchParams();
    if (searchQuery) params.set('search_query', searchQuery);
    if (userFilterValue) params.set('user_filter', userFilterValue);
    if (timeFilterValue) params.set('time_filter', timeFilterValue);
    if (ixIdEnabled) params.set('ix_id', '1');
    
    const url = `${window.location.pathname}?${params.toString()}`;
    
    // Fetch fresh data and replace table
    fetch(url)
      .then(response => response.text())
      .then(html => {
        const parser = new DOMParser();
        const doc = parser.parseFromString(html, 'text/html');
        const newTable = doc.querySelector('.TrackListenedClass');
        const currentTable = document.querySelector('.TrackListenedClass');
        
        if (newTable && currentTable) {
          currentTable.innerHTML = newTable.innerHTML;
          // Rebind event listeners with fresh elements
          initializeTrackSearch();
          if (ixIdEnabled) {
            updateVisibleRowIxIds();
          }
        }
      })
      .catch(error => console.error('Error refreshing table:', error));
  }

  // --- Helper utilities ---
  const normalize = (v) => (v || "").toLowerCase();
  const collectRows = (tableId) => {
    const table = document.getElementById(tableId);
    return table ? Array.from(table.querySelectorAll("tbody tr")) : [];
  };
  
  const getTrackTable = () => document.querySelector(".TrackListenedClass");
  const getTrackRows = () => Array.from(document.querySelectorAll(".TrackListenedClass tbody tr"));
  const isRowVisible = (row) => !row.hidden && row.style.display !== "none" && row.style.visibility !== "hidden";

  // Generic text filter with table refresh
  const filterRowsByText = (rows, rawQuery) => {
    const query = normalize((rawQuery || "").trim());
    console.log("🔍 Filtering tracks for query:", query);
    if (!rows.length) return;
    
    let visibleCount = 0;
    let hiddenCount = 0;
    
    // If query is empty, refresh table to show all entries
    if (!query) {
      refreshTableWithAllData();
      return;
    }
    
    rows.forEach((row, index) => {
      const haystack = normalize(row.textContent);
      const shouldShow = !query || haystack.includes(query);
      
      console.log(`🔍 Live Row ${index}: "${haystack.substring(0, 50)}..." -> ${shouldShow ? 'SHOW' : 'HIDE'}`);
      
      // More forceful hiding approach
      if (shouldShow) {
        row.hidden = false;
        row.style.visibility = "visible";
        row.classList.remove("search-hidden");
      } else {
        row.hidden = true;
        row.style.visibility = "hidden";
        row.classList.add("search-hidden");
      }
      
      if (shouldShow) {
        visibleCount++;
      } else {
        hiddenCount++;
      }
    });
    
    console.log(`🔍 Live Result: ${visibleCount} visible, ${hiddenCount} hidden`);
  };

  // --- 🎧 TRACK LISTENINGS ---
  const trackSearch = document.getElementById("search_query");
  const userFilter = document.getElementById("user_filter");
  const timeFilter = document.getElementById("time_filter");
  const trackTable = document.querySelector(".TrackListenedClass");
  const trackRows = trackTable ? Array.from(trackTable.querySelectorAll("tbody tr")) : [];
  
  console.log("🔍 Track search found:", !!trackSearch);
  console.log("🔍 User filter found:", !!userFilter);
  console.log("🔍 Time filter found:", !!timeFilter);
  console.log("🔍 Track table found:", !!trackTable);
  console.log("🔍 Track rows found:", trackRows.length);
  
  // Ensure search inputs are visible
  if (trackSearch) {
    trackSearch.style.display = "";
    trackSearch.style.visibility = "visible";
    trackSearch.style.opacity = "1";
    console.log("🔍 Track search input made visible");
  }
  
  // Only make user/time filters visible if they exist (track section only)
  if (userFilter && trackTable) {
    userFilter.style.display = "";
    userFilter.style.visibility = "visible";
    userFilter.style.opacity = "1";
    console.log("🔍 User filter made visible");
  }
  
  if (timeFilter && trackTable) {
    timeFilter.style.display = "";
    timeFilter.style.visibility = "visible";
    timeFilter.style.opacity = "1";
    console.log("🔍 Time filter made visible");
  }
  
  if (trackSearch) {
    const filterTrackRows = () => {
      const query = normalize(trackSearch.value.trim());
      const userFilterValue = userFilter ? userFilter.value : "";
      const timeFilterValue = timeFilter ? timeFilter.value : "";
      
      console.log("🔍 Filtering tracks for query:", query);
      console.log("🔍 User filter:", userFilterValue);
      console.log("🔍 Time filter:", timeFilterValue);
      const rows = getTrackRows();
      if (!rows.length) return;
      
      let visibleCount = 0;
      let hiddenCount = 0;
      
      rows.forEach((row, index) => {
        const cells = row.querySelectorAll("td");
        // Get actual text content from spans and links, not just cell content
        const ixId = normalize(cells[0]?.querySelector('.ix-id-badge')?.textContent || cells[0]?.textContent || "");
        const listener = normalize(cells[3]?.querySelector('span')?.textContent || cells[3]?.textContent || "");
        const artist = normalize(cells[11]?.textContent || "");
        const trackname = normalize(cells[13]?.querySelector('span')?.textContent || cells[13]?.textContent || "");
        const combined = `${ixId} ${listener} ${artist} ${trackname}`.trim();
        
        // Apply filters
        let shouldShow = !query || combined.includes(query);
        
        // User filter - check if current user matches listener
        if (userFilterValue && shouldShow) {
          const isCurrentUser = listener === userFilterValue;
          shouldShow = isCurrentUser;
          console.log(`🔍 User filter: ${listener} === ${userFilterValue} -> ${shouldShow}`);
        }
        
        // Time filter - check timestamp (simplified for now)
        if (timeFilterValue && shouldShow) {
          const timeCell = cells[5]?.textContent || ""; // "📆 {{ track.listened_at }} 📆"
          const timeMatch = checkTimeFilter(timeCell, timeFilterValue);
          shouldShow = timeMatch;
          console.log(`🔍 Time filter: ${timeCell} -> ${shouldShow}`);
        }
        
        console.log(`🔍 Track Row ${index}:`);
        console.log(`  - Listener: "${listener}"`);
        console.log(`  - Artist: "${artist}"`);
        console.log(`  - Track: "${trackname}"`);
        console.log(`  - Combined: "${combined}"`);
        console.log(`  - Query: "${query}"`);
        console.log(`  - Should show: ${shouldShow}`);
        console.log(`  -> ${shouldShow ? 'SHOW' : 'HIDE'}`);
        
        // More forceful hiding approach
        if (shouldShow) {
          row.hidden = false;
          row.style.visibility = "visible";
          row.classList.remove("search-hidden");
        } else {
          row.hidden = true;
          row.style.visibility = "hidden";
          row.classList.add("search-hidden");
        }
        
        if (shouldShow) {
          visibleCount++;
        } else {
          hiddenCount++;
        }
      });
      
      console.log(`🔍 Track Result: ${visibleCount} visible, ${hiddenCount} hidden`);
      
      // Update IX-IDs for visible rows and show/hide column based on search
      if (ixIdEnabled || query) {
        updateVisibleRowIxIds();
        // Show IX-ID column when searching, even if toggle is not enabled
        if (query && !ixIdEnabled) {
          const ixIdColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
          ixIdColumn.forEach(cell => {
            cell.style.display = "";
          });
        }
      } else if (!query && !ixIdEnabled) {
        // Hide IX-ID column when search is cleared and toggle is off
        const ixIdColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
        ixIdColumn.forEach(cell => {
          cell.style.display = "none";
        });
      }
    };
    
    // Helper function for time filtering
    const checkTimeFilter = (timeCell, filter) => {
      if (!filter) return true;
      
      // Extract date from time cell (format: "📆 2024-02-21 15:30:45 📆")
      const dateMatch = timeCell.match(/(\d{4}-\d{2}-\d{2})/);
      if (!dateMatch) return true;
      
      const rowDate = new Date(dateMatch[1]);
      const now = new Date();
      
      switch(filter) {
        case 'today':
          return rowDate.toDateString() === now.toDateString();
        case 'week':
          const weekAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000);
          return rowDate >= weekAgo;
        case 'month':
          const monthAgo = new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000);
          return rowDate >= monthAgo;
        default:
          return true;
      }
    };
    
    // Function to sort rows chronologically
    const sortRowsChronologically = () => {
      const sortedRows = Array.from(trackRows).sort((a, b) => {
        const timeA = a.querySelector('td:nth-child(6)')?.textContent || ""; // "📆 {{ track.listened_at }} 📆"
        const timeB = b.querySelector('td:nth-child(6)')?.textContent || "";
        
        const dateMatchA = timeA.match(/(\d{4}-\d{2}-\d{2})/);
        const dateMatchB = timeB.match(/(\d{4}-\d{2}-\d{2})/);
        
        if (!dateMatchA || !dateMatchB) return 0;
        
        const dateA = new Date(dateMatchA[1]);
        const dateB = new Date(dateMatchB[1]);
        
        return dateA.getTime() - dateB.getTime(); // Ascending (newest first = 1)
      });
      
      // Reorder DOM elements
      const tbody = trackTable.querySelector('tbody');
      sortedRows.forEach(row => tbody.appendChild(row));
      
      console.log("🔍 Rows sorted chronologically");
    };
    
    // Initialize track search functionality
  function initializeTrackSearch() {
    if (!trackSearch) return;
    
    trackSearch.addEventListener("input", () => {
      const query = trackSearch.value.trim();
      if (query) {
        filterTrackRows();
        if (ixIdEnabled) {
          // Reassign IX-IDs to visible rows only so Track-Row = IX-ID
          updateVisibleRowIxIds();
        }
      } else {
        refreshTableWithAllData(); // Refresh table when query is cleared
      }
    });
    
    if (userFilter) userFilter.addEventListener("change", () => {
      refreshTableWithAllData(); // Refresh table for user filter
    });
    
    if (timeFilter) timeFilter.addEventListener("change", () => {
      refreshTableWithAllData(); // Refresh table for time filter
    });
  }

  if (trackSearch) {
    initializeTrackSearch();
  }
    
    // Initial sort and filter
    if (trackRows.length > 0) {
      sortRowsChronologically();
      filterTrackRows();
      // Initialize IX-IDs on page load if enabled OR if there's a search query
      initializeTrackSearch();
      const hasSearchQuery = trackSearch && trackSearch.value.trim();
      // Always update Track IX-IDs on page load (newest = 1)
      updateVisibleRowIxIds();
      // Show IX-ID column when searching, even if toggle is not enabled
      if (hasSearchQuery && !ixIdEnabled) {
        const ixIdColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
        ixIdColumn.forEach(cell => {
          cell.style.display = "";
        });
      }
    }
  }

  // --- 📢 ADS LISTENINGS ---
  const adsSearch = document.getElementById("search_query_ads");
  const adsRows = collectRows("adsListeningsTable");

  console.log("🔍 Ads search found:", !!adsSearch);
  console.log("🔍 Ads rows found:", adsRows.length);

  // Ensure ads search input is visible
  if (adsSearch) {
    adsSearch.style.display = "";
    adsSearch.style.visibility = "visible";
    adsSearch.style.opacity = "1";
    console.log("🔍 Ads search input made visible");
  }

  if (adsSearch) {
    const filterAdsRows = () => {
      const query = normalize(adsSearch.value.trim());
      console.log("🔍 Filtering ads for query:", query);
      if (!adsRows.length) return;

      let visibleCount = 0;
      let hiddenCount = 0;

      adsRows.forEach((row, index) => {
        const cells = row.querySelectorAll("td");
        const viewer = normalize(cells[1]?.textContent);
        const advertiser = normalize(cells[5]?.textContent);
        const campaign = normalize(cells[7]?.textContent);
        const combined = `${viewer} ${advertiser} ${campaign}`;
        const shouldShow = !query || combined.includes(query);

        console.log(`🔍 Ads Row ${index}: "${combined.substring(0, 50)}..." -> ${shouldShow ? 'SHOW' : 'HIDE'}`);

        if (shouldShow) {
          row.hidden = false;
          row.style.visibility = "visible";
          row.classList.remove("search-hidden");
        } else {
          row.hidden = true;
          row.style.visibility = "hidden";
          row.classList.add("search-hidden");
        }

        if (shouldShow) {
          visibleCount++;
        } else {
          hiddenCount++;
        }
      });

      console.log(`🔍 Ads Result: ${visibleCount} visible, ${hiddenCount} hidden`);
    };

    adsSearch.addEventListener("input", filterAdsRows);
    if (adsRows.length > 0) {
      filterAdsRows();
    }
  }

  // --- LIVE SESSIONS / VIEWER WATCHTIME ---
  const liveSearch = document.getElementById("search_query_live");
  const liveRows = [
    ...collectRows("liveSessionsTable"),
    ...collectRows("liveViewerTable"),
  ];

  console.log("🔍 Live search found:", !!liveSearch);
  console.log("🔍 Live rows found:", liveRows.length);
  
  // --- Live IX-ID Functionality ---
  let liveIxIdEnabled = false;
  let liveIxIdCounter = 1;
  
  const liveIxIdToggle = document.getElementById("live_ix_id_toggle");
  const liveIxIdHeaders = document.querySelectorAll(".ix-id-header");
  const liveIxIdCells = document.querySelectorAll(".ix-id-cell");
  
  if (liveIxIdToggle) {
    liveIxIdToggle.addEventListener("click", () => {
      liveIxIdEnabled = !liveIxIdEnabled;
      liveIxIdToggle.textContent = liveIxIdEnabled ? "Live IX-ID: ON" : "Live IX-ID: OFF";
      liveIxIdToggle.classList.toggle("active", liveIxIdEnabled);
      
      // Toggle Live IX-ID column visibility
      const liveIxIdColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
      liveIxIdColumn.forEach(cell => {
        cell.style.display = liveIxIdEnabled ? "" : "none";
      });
      
      // When enabling Live IX-ID, ensure all visible rows show their original IX-ID
      if (liveIxIdEnabled) {
        updateLiveIxIds();
      }
      
      console.log("🔢 Live IX-ID mode:", liveIxIdEnabled ? "ENABLED" : "DISABLED");
    });
  }
  
  function updateLiveIxIds() {
    // Get all live rows and sort them by timestamp (newest first)
    const allLiveRows = Array.from(document.querySelectorAll("#liveSessionsTable tbody tr, #liveViewerTable tbody tr"));
    
    // Sort by timestamp to get chronological order (newest first = ID 1)
    const sortedLiveRows = allLiveRows.slice().sort((a, b) => {
      // For live sessions table: timestamp is in column 5 (was 4)
      // For live viewer table: timestamp is in column 5 (was 4)
      const dateA = a.querySelector('td:nth-child(5)')?.textContent.trim(); // Timestamp column (was 8, now 5)
      const dateB = b.querySelector('td:nth-child(5)')?.textContent.trim();
      return new Date(dateB) - new Date(dateA); // DESC: newest first
    });
    
    // Assign Live IX-IDs based on chronological order to ALL rows
    sortedLiveRows.forEach((row, index) => {
      const liveIxIdBadge = row.querySelector(".ix-id-badge");
      if (liveIxIdBadge) {
        const liveChronologicalId = index + 1;
        liveIxIdBadge.textContent = liveChronologicalId;
        row.setAttribute("data-live-ix-id", liveChronologicalId);
      }
    });
    
    console.log(`🔢 Updated Live IX-IDs for ${sortedLiveRows.length} rows in chronological order`);
  }
  
  function updateVisibleLiveIxIds() {
    // Get only visible live rows and sort them chronologically
    const visibleLiveRows = liveRows.filter(isRowVisible);

    // newest FIRST => ID 1 should be newest
    const sortedVisibleLiveRows = visibleLiveRows.slice().sort((a, b) => {
      const dateA = a.querySelector('td:nth-child(5)')?.textContent.trim(); // Timestamp column (was 8, now 5)
      const dateB = b.querySelector('td:nth-child(5)')?.textContent.trim();
      return new Date(dateB) - new Date(dateA); // DESC: newest first
    });

    sortedVisibleLiveRows.forEach((row, index) => {
      const badge = row.querySelector(".ix-id-badge");
      if (badge) {
        const id = index + 1;
        badge.textContent = id;
        row.setAttribute("data-live-ix-id", id);
      }
    });

    console.log(`🔢 Updated Live IX-IDs for ${sortedVisibleLiveRows.length} visible rows (newest = 1)`);
  }
  
  // Ensure live search input is visible
  if (liveSearch) {
    liveSearch.style.display = "";
    liveSearch.style.visibility = "visible";
    liveSearch.style.opacity = "1";
    console.log("🔍 Live search input made visible");
  }

  if (liveSearch) {
    const filterLiveRows = () => {
      const query = normalize(liveSearch.value.trim());
      console.log("🔍 Filtering live for query:", query);
      if (!liveRows.length) return;
      
      let visibleCount = 0;
      let hiddenCount = 0;
      
      liveRows.forEach((row, index) => {
        const text = normalize(row.textContent);
        const shouldShow = !query || text.includes(query);
        
        console.log(`🔍 Live Row ${index}: "${text.substring(0, 50)}..." -> ${shouldShow ? 'SHOW' : 'HIDE'}`);
        
        // More forceful hiding approach
        if (shouldShow) {
          row.hidden = false;
          row.style.visibility = "visible";
          row.classList.remove("search-hidden");
        } else {
          row.hidden = true;
          row.style.visibility = "hidden";
          row.classList.add("search-hidden");
        }
        
        if (shouldShow) {
          visibleCount++;
        } else {
          hiddenCount++;
        }
      });
      
      console.log(`🔍 Live Result: ${visibleCount} visible, ${hiddenCount} hidden`);
      
      // Update Live IX-IDs for visible rows and show/hide column based on search
      if (liveIxIdEnabled || query) {
        updateVisibleLiveIxIds();
        // Show Live IX-ID column when searching, even if toggle is not enabled
        if (query && !liveIxIdEnabled) {
          const liveIxIdColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
          liveIxIdColumn.forEach(cell => {
            cell.style.display = "";
          });
        }
      } else if (!query && !liveIxIdEnabled) {
        // Hide Live IX-ID column when search is cleared and toggle is off
        const liveIxIdColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
        liveIxIdColumn.forEach(cell => {
          cell.style.display = "none";
        });
      }
    };
    
    liveSearch.addEventListener("input", filterLiveRows);
    if (liveRows.length > 0) {
      filterLiveRows();
      // Always update Live IX-IDs on page load (newest = 1)
      updateLiveIxIds();
      // Show Live IX-ID column when searching, even if toggle is not enabled
      const hasLiveSearchQuery = liveSearch && liveSearch.value.trim();
      if (hasLiveSearchQuery && !liveIxIdEnabled) {
        const liveIxIdColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
        liveIxIdColumn.forEach(cell => {
          cell.style.display = "";
        });
      }
    }
  }
});
