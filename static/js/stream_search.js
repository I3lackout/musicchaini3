document.addEventListener("DOMContentLoaded", () => {
  console.log("🔍 Stream search script loaded");

  // Helper to normalize strings
  const normalize = (v) => (v || "").toLowerCase();
  
  // Helper utilities
  const getTableRows = (table) => table ? Array.from(table.querySelectorAll("tbody tr")) : [];
  const isRowVisible = (row) => !row.hidden && row.style.display !== "none" && row.style.visibility !== "hidden";

  // --- Track-IA IX-ID Functionality ---
  let trackIxEnabled = false;
  const trackIxToggle = document.getElementById("track_ix_toggle");
  
  if (trackIxToggle) {
    trackIxToggle.addEventListener("click", () => {
      trackIxEnabled = !trackIxEnabled;
      trackIxToggle.textContent = trackIxEnabled ? "Track-IA: ON" : "Track-IA: OFF";
      trackIxToggle.classList.toggle("active", trackIxEnabled);
      
      const trackIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
      trackIxColumn.forEach(cell => {
        cell.style.display = trackIxEnabled ? "" : "none";
      });
      
      if (trackIxEnabled) {
        updateTrackIxIds();
      }
      
      console.log("🔢 Track-IA mode:", trackIxEnabled ? "ENABLED" : "DISABLED");
    });
  }
  
  function updateTrackIxIds() {
    // Get track-interactions table specifically (same logic as search config)
    const searchForm1 = document.getElementById('streamSearchForm1');
    if (!searchForm1) return;
    
    let nextElement = searchForm1.nextElementSibling;
    let trackTable = null;
    while (nextElement) {
      if (nextElement.tagName === 'TABLE') {
        trackTable = nextElement;
        break;
      }
      nextElement = nextElement.nextElementSibling;
    }
    if (!trackTable) return;
    
    const allTrackRows = Array.from(trackTable.querySelectorAll("tbody tr"));
    
    // Sort by timestamp to get chronological order (newest first = ID 1)
    // Time column is column 7 (after adding IX-ID column)
    const sortedTrackRows = allTrackRows.slice().sort((a, b) => {
      const dateA = a.querySelector('td:nth-child(7)')?.textContent.trim(); // Time column
      const dateB = b.querySelector('td:nth-child(7)')?.textContent.trim();
      return new Date(dateB) - new Date(dateA); // DESC: newest first
    });
    
    // Assign Track IX-IDs based on chronological order to ALL rows
    sortedTrackRows.forEach((row, index) => {
      const trackIxBadge = row.querySelector(".ix-id-badge");
      if (trackIxBadge) {
        const trackChronologicalId = index + 1;
        trackIxBadge.textContent = trackChronologicalId;
        row.setAttribute("data-track-ix-id", trackChronologicalId);
      }
    });
    
    console.log(`🔢 Updated Track-IA IX-IDs for ${sortedTrackRows.length} rows in chronological order`);
  }
  
  function updateVisibleTrackIxIds() {
    // Get track-interactions table specifically (same logic as search config)
    const searchForm1 = document.getElementById('streamSearchForm1');
    if (!searchForm1) return;
    
    let nextElement = searchForm1.nextElementSibling;
    let trackTable = null;
    while (nextElement) {
      if (nextElement.tagName === 'TABLE') {
        trackTable = nextElement;
        break;
      }
      nextElement = nextElement.nextElementSibling;
    }
    if (!trackTable) return;
    
    const visibleTrackRows = Array.from(trackTable.querySelectorAll("tbody tr")).filter(isRowVisible);

    // newest FIRST => ID 1 should be newest
    const sortedVisibleTrackRows = visibleTrackRows.slice().sort((a, b) => {
      const dateA = a.querySelector('td:nth-child(7)')?.textContent.trim(); // Time column
      const dateB = b.querySelector('td:nth-child(7)')?.textContent.trim();
      return new Date(dateB) - new Date(dateA); // DESC: newest first
    });

    sortedVisibleTrackRows.forEach((row, index) => {
      const badge = row.querySelector(".ix-id-badge");
      if (badge) {
        const id = index + 1;
        badge.textContent = id;
        row.setAttribute("data-track-ix-id", id);
      }
    });

    console.log(`🔢 Updated Track-IA IX-IDs for ${sortedVisibleTrackRows.length} visible rows (newest = 1)`);
  }

  // --- Profile-IA IX-ID Functionality ---
  let profileIxEnabled = false;
  const profileIxToggle = document.getElementById("profile_ix_toggle");
  
  if (profileIxToggle) {
    profileIxToggle.addEventListener("click", () => {
      profileIxEnabled = !profileIxEnabled;
      profileIxToggle.textContent = profileIxEnabled ? "Profile-IA: ON" : "Profile-IA: OFF";
      profileIxToggle.classList.toggle("active", profileIxEnabled);
      
      const profileIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
      profileIxColumn.forEach(cell => {
        cell.style.display = profileIxEnabled ? "" : "none";
      });
      
      if (profileIxEnabled) {
        updateProfileIxIds();
      }
      
      console.log("🔢 Profile-IA mode:", profileIxEnabled ? "ENABLED" : "DISABLED");
    });
  }
  
  function updateProfileIxIds() {
    // Get profile-interactions table specifically (same logic as search config)
    const searchForm3 = document.getElementById('streamSearchForm3');
    if (!searchForm3) return;
    
    let nextElement = searchForm3.nextElementSibling;
    let profileTable = null;
    while (nextElement) {
      if (nextElement.tagName === 'TABLE') {
        profileTable = nextElement;
        break;
      }
      nextElement = nextElement.nextElementSibling;
    }
    if (!profileTable) return;
    
    const allProfileRows = Array.from(profileTable.querySelectorAll("tbody tr"));
    
    // Sort by timestamp to get chronological order (newest first = ID 1)
    // Time column is column 6 (after adding IX-ID column)
    const sortedProfileRows = allProfileRows.slice().sort((a, b) => {
      const dateA = a.querySelector('td:nth-child(6)')?.textContent.trim(); // Time column
      const dateB = b.querySelector('td:nth-child(6)')?.textContent.trim();
      return new Date(dateB) - new Date(dateA); // DESC: newest first
    });
    
    // Assign Profile IX-IDs based on chronological order to ALL rows
    sortedProfileRows.forEach((row, index) => {
      const profileIxBadge = row.querySelector(".ix-id-badge");
      if (profileIxBadge) {
        const profileChronologicalId = index + 1;
        profileIxBadge.textContent = profileChronologicalId;
        row.setAttribute("data-profile-ix-id", profileChronologicalId);
      }
    });
    
    console.log(`🔢 Updated Profile-IA IX-IDs for ${sortedProfileRows.length} rows in chronological order`);
  }
  
  function updateVisibleProfileIxIds() {
    // Get profile-interactions table specifically (same logic as search config)
    const searchForm3 = document.getElementById('streamSearchForm3');
    if (!searchForm3) return;
    
    let nextElement = searchForm3.nextElementSibling;
    let profileTable = null;
    while (nextElement) {
      if (nextElement.tagName === 'TABLE') {
        profileTable = nextElement;
        break;
      }
      nextElement = nextElement.nextElementSibling;
    }
    if (!profileTable) return;
    
    const visibleProfileRows = Array.from(profileTable.querySelectorAll("tbody tr")).filter(isRowVisible);

    // newest FIRST => ID 1 should be newest
    const sortedVisibleProfileRows = visibleProfileRows.slice().sort((a, b) => {
      const dateA = a.querySelector('td:nth-child(6)')?.textContent.trim(); // Time column
      const dateB = b.querySelector('td:nth-child(6)')?.textContent.trim();
      return new Date(dateB) - new Date(dateA); // DESC: newest first
    });

    sortedVisibleProfileRows.forEach((row, index) => {
      const badge = row.querySelector(".ix-id-badge");
      if (badge) {
        const id = index + 1;
        badge.textContent = id;
        row.setAttribute("data-profile-ix-id", id);
      }
    });

    console.log(`🔢 Updated Profile-IA IX-IDs for ${sortedVisibleProfileRows.length} visible rows (newest = 1)`);
  }

  // --- Live-IA IX-ID Functionality ---
  let liveIxEnabled = false;
  const liveIxToggle = document.getElementById("live_ix_toggle");
  
  if (liveIxToggle) {
    liveIxToggle.addEventListener("click", () => {
      liveIxEnabled = !liveIxEnabled;
      liveIxToggle.textContent = liveIxEnabled ? "Live-IA: ON" : "Live-IA: OFF";
      liveIxToggle.classList.toggle("active", liveIxEnabled);
      
      const liveIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
      liveIxColumn.forEach(cell => {
        cell.style.display = liveIxEnabled ? "" : "none";
      });
      
      if (liveIxEnabled) {
        updateLiveIxIds();
      }
      
      console.log("🔢 Live-IA mode:", liveIxEnabled ? "ENABLED" : "DISABLED");
    });
  }
  
  function updateLiveIxIds() {
    // Get live-interactions table specifically (same logic as search config)
    const searchForm3 = document.getElementById('streamSearchForm3');
    if (!searchForm3) return;
    
    let nextElement = searchForm3.nextElementSibling;
    let liveTable = null;
    while (nextElement) {
      if (nextElement.tagName === 'TABLE') {
        liveTable = nextElement;
        break;
      }
      nextElement = nextElement.nextElementSibling;
    }
    if (!liveTable) return;
    
    const allLiveRows = Array.from(liveTable.querySelectorAll("tbody tr"));
    
    // Sort by timestamp to get chronological order (newest first = ID 1)
    // Timestamp column is column 9 (after adding IX-ID column)
    const sortedLiveRows = allLiveRows.slice().sort((a, b) => {
      const dateA = a.querySelector('td:nth-child(9)')?.textContent.trim(); // Timestamp column
      const dateB = b.querySelector('td:nth-child(9)')?.textContent.trim();
      return new Date(dateB) - new Date(dateA); // DESC: newest first
    });
    
    // Assign Live IX-IDs based on chronological order to ALL rows
    sortedLiveRows.forEach((row, index) => {
      const liveIxBadge = row.querySelector(".ix-id-badge");
      if (liveIxBadge) {
        const liveChronologicalId = index + 1;
        liveIxBadge.textContent = liveChronologicalId;
        row.setAttribute("data-live-ix-id", liveChronologicalId);
      }
    });
    
    console.log(`🔢 Updated Live-IA IX-IDs for ${sortedLiveRows.length} rows in chronological order`);
  }
  
  function updateVisibleLiveIxIds() {
    // Get live-interactions table specifically (same logic as search config)
    const searchForm2 = document.getElementById('streamSearchForm2');
    console.log("🔍 SIA Debug: searchForm2 found:", !!searchForm2);
    if (!searchForm2) return;
    
    let nextElement = searchForm2.nextElementSibling;
    let liveTable = null;
    while (nextElement) {
      if (nextElement.tagName === 'TABLE') {
        liveTable = nextElement;
        break;
      }
      nextElement = nextElement.nextElementSibling;
    }
    console.log("🔍 SIA Debug: liveTable found:", !!liveTable);
    if (!liveTable) return;
    
    const visibleLiveRows = Array.from(liveTable.querySelectorAll("tbody tr")).filter(isRowVisible);
    console.log("🔍 SIA Debug: visibleLiveRows count:", visibleLiveRows.length);

    // newest FIRST => ID 1 should be newest
    const sortedVisibleLiveRows = visibleLiveRows.slice().sort((a, b) => {
      const dateA = a.querySelector('td:nth-child(9)')?.textContent.trim(); // Timestamp column
      const dateB = b.querySelector('td:nth-child(9)')?.textContent.trim();
      return new Date(dateB) - new Date(dateA); // DESC: newest first
    });

    console.log("🔍 SIA Debug: sortedVisibleLiveRows count:", sortedVisibleLiveRows.length);

    sortedVisibleLiveRows.forEach((row, index) => {
      const badge = row.querySelector(".ix-id-badge");
      if (badge) {
        const id = index + 1;
        badge.textContent = id;
        row.setAttribute("data-live-ix-id", id);
      }
    });

    console.log(`🔢 Updated Live-IA IX-IDs for ${sortedVisibleLiveRows.length} visible rows (newest = 1)`);
  }

  // --- Ad-IA IX-ID Functionality ---
  let adIxEnabled = false;
  const adIxToggle = document.getElementById("ad_ix_toggle");

  if (adIxToggle) {
    adIxToggle.addEventListener("click", () => {
      adIxEnabled = !adIxEnabled;
      adIxToggle.textContent = adIxEnabled ? "Ad-IA: ON" : "Ad-IA: OFF";
      adIxToggle.classList.toggle("active", adIxEnabled);

      const adIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
      adIxColumn.forEach(cell => {
        cell.style.display = adIxEnabled ? "" : "none";
      });

      if (adIxEnabled) {
        updateAdIxIds();
      }

      console.log("🔢 Ad-IA mode:", adIxEnabled ? "ENABLED" : "DISABLED");
    });
  }

  function updateAdIxIds() {
    // Get ad-interactions table specifically (same logic as search config)
    const searchForm4 = document.getElementById('streamSearchForm4');
    if (!searchForm4) return;
    
    let nextElement = searchForm4.nextElementSibling;
    let adTable = null;
    while (nextElement) {
      if (nextElement.tagName === 'TABLE') {
        adTable = nextElement;
        break;
      }
      nextElement = nextElement.nextElementSibling;
    }
    if (!adTable) return;
    
    const allAdRows = Array.from(adTable.querySelectorAll("tbody tr"));
    
    // Sort by timestamp to get chronological order (newest first = ID 1)
    // Timestamp column is column 10 (after adding IX-ID column)
    const sortedAdRows = allAdRows.slice().sort((a, b) => {
      const dateA = a.querySelector('td:nth-child(10)')?.textContent.trim(); // Timestamp column
      const dateB = b.querySelector('td:nth-child(10)')?.textContent.trim();
      return new Date(dateB) - new Date(dateA); // DESC: newest first
    });
    
    // Assign Ad IX-IDs based on chronological order to ALL rows
    sortedAdRows.forEach((row, index) => {
      const adIxBadge = row.querySelector(".ix-id-badge");
      if (adIxBadge) {
        const adChronologicalId = index + 1;
        adIxBadge.textContent = adChronologicalId;
        row.setAttribute("data-ad-ix-id", adChronologicalId);
      }
    });
    
    console.log(`🔢 Updated Ad-IA IX-IDs for ${sortedAdRows.length} rows in chronological order`);
  }
  
  function updateVisibleAdIxIds() {
    // Get ad-interactions table specifically (same logic as search config)
    const searchForm4 = document.getElementById('streamSearchForm4');
    if (!searchForm4) return;
    
    let nextElement = searchForm4.nextElementSibling;
    let adTable = null;
    while (nextElement) {
      if (nextElement.tagName === 'TABLE') {
        adTable = nextElement;
        break;
      }
      nextElement = nextElement.nextElementSibling;
    }
    if (!adTable) return;
    
    const visibleAdRows = Array.from(adTable.querySelectorAll("tbody tr")).filter(isRowVisible);

    // newest FIRST => ID 1 should be newest
    const sortedVisibleAdRows = visibleAdRows.slice().sort((a, b) => {
      const dateA = a.querySelector('td:nth-child(10)')?.textContent.trim(); // Timestamp column
      const dateB = b.querySelector('td:nth-child(10)')?.textContent.trim();
      return new Date(dateB) - new Date(dateA); // DESC: newest first
    });

    sortedVisibleAdRows.forEach((row, index) => {
      const badge = row.querySelector(".ix-id-badge");
      if (badge) {
        const id = index + 1;
        badge.textContent = id;
        row.setAttribute("data-ad-ix-id", id);
      }
    });

    console.log(`🔢 Updated Ad-IA IX-IDs for ${sortedVisibleAdRows.length} visible rows (newest = 1)`);
  }

  // Stream search configurations - target tables more specifically
  const searchConfigs = [
    { 
      inputId: 'search_query_stream1', 
      ixType: 'track',
      // Find the table that comes after the first search form
      getTable: () => {
        const searchForm1 = document.getElementById('streamSearchForm1');
        if (searchForm1) {
          let nextElement = searchForm1.nextElementSibling;
          while (nextElement) {
            if (nextElement.tagName === 'TABLE') {
              return nextElement;
            }
            nextElement = nextElement.nextElementSibling;
          }
        }
        return null;
      }
    },
    { 
      inputId: 'search_query_stream2',
      ixType: 'live',
      // Find the table that comes after the second search form
      getTable: () => {
        const searchForm2 = document.getElementById('streamSearchForm2');
        if (searchForm2) {
          let nextElement = searchForm2.nextElementSibling;
          while (nextElement) {
            if (nextElement.tagName === 'TABLE') {
              return nextElement;
            }
            nextElement = nextElement.nextElementSibling;
          }
        }
        return null;
      }
    },
    { 
      inputId: 'search_query_stream3',
      ixType: 'profile',
      // Find the table that comes after the third search form
      getTable: () => {
        const searchForm3 = document.getElementById('streamSearchForm3');
        if (searchForm3) {
          let nextElement = searchForm3.nextElementSibling;
          while (nextElement) {
            if (nextElement.tagName === 'TABLE') {
              return nextElement;
            }
            nextElement = nextElement.nextElementSibling;
          }
        }
        return null;
      }
    },
    {
      inputId: 'search_query_stream4',
      ixType: 'ad',
      // Find the table that comes after the fourth search form
      getTable: () => {
        const searchForm4 = document.getElementById('streamSearchForm4');
        if (searchForm4) {
          let nextElement = searchForm4.nextElementSibling;
          while (nextElement) {
            if (nextElement.tagName === 'TABLE') {
              return nextElement;
            }
            nextElement = nextElement.nextElementSibling;
          }
        }
        return null;
      }
    },
    {
      inputId: 'search_query_stream5',
      ixType: 'aia',
      // Find the table that comes after the fifth search form
      getTable: () => {
        const searchForm5 = document.getElementById('streamSearchForm5');
        if (searchForm5) {
          let nextElement = searchForm5.nextElementSibling;
          while (nextElement) {
            if (nextElement.tagName === 'TABLE') {
              return nextElement;
            }
            nextElement = nextElement.nextElementSibling;
          }
        }
        return null;
      }
    }
  ];

  searchConfigs.forEach(config => {
    const input = document.getElementById(config.inputId);
    
    console.log(`🔍 Stream search input ${config.inputId} found:`, !!input);
    
    if (!input) return; // Skip if input doesn't exist
    
    const table = config.getTable();
    console.log(`🔍 Stream search table for ${config.inputId} found:`, !!table);
    
    if (!table) return; // Skip if table doesn't exist

    const rows = table.querySelectorAll("tbody tr");
    console.log(`🔍 Stream search rows for ${config.inputId} found:`, rows.length);
    
    if (!rows.length) return; // Skip if no rows exist

    // Function to filter this specific table
    const filterRows = () => {
      const query = normalize(input.value.trim());
      console.log(`🔍 Filtering stream ${config.inputId} for query:`, query);
      console.log(`🔍 Processing ${rows.length} rows`);
      
      let visibleCount = 0;
      let hiddenCount = 0;
      
      rows.forEach((row, index) => {
        const text = normalize(row.textContent);
        const shouldShow = !query || text.includes(query);
        
        console.log(`🔍 Row ${index}: "${text.substring(0, 50)}..." -> ${shouldShow ? 'SHOW' : 'HIDE'}`);
        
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
      
      console.log(`🔍 Result: ${visibleCount} visible, ${hiddenCount} hidden`);
      
      // Update appropriate IX-IDs based on config type and show/hide columns
      switch(config.ixType) {
        case 'track':
          if (trackIxEnabled || query) {
            updateVisibleTrackIxIds();
            // Show Track-IX column when searching, even if toggle is not enabled
            if (query && !trackIxEnabled) {
              const trackIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
              trackIxColumn.forEach(cell => {
                cell.style.display = "";
              });
            }
          } else if (!query && !trackIxEnabled) {
            // Hide Track-IX column when search is cleared and toggle is off
            const trackIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
            trackIxColumn.forEach(cell => {
              cell.style.display = "none";
            });
          }
          break;
        case 'profile':
          if (profileIxEnabled || query) {
            updateVisibleProfileIxIds();
            // Show Profile-IX column when searching, even if toggle is not enabled
            if (query && !profileIxEnabled) {
              const profileIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
              profileIxColumn.forEach(cell => {
                cell.style.display = "";
              });
            }
          } else if (!query && !profileIxEnabled) {
            // Hide Profile-IX column when search is cleared and toggle is off
            const profileIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
            profileIxColumn.forEach(cell => {
              cell.style.display = "none";
            });
          }
          break;
        case 'live':
          if (query) {
            updateVisibleLiveIxIds();
            // Show Live-IX column when searching
            const liveIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
            liveIxColumn.forEach(cell => {
              cell.style.display = "";
            });
          } else if (!query) {
            // Hide Live-IX column when search is cleared
            const liveIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
            liveIxColumn.forEach(cell => {
              cell.style.display = "none";
            });
          }
          break;
        case 'ad':
          if (query) {
            updateVisibleAdIxIds();
            // Show Ad-IX column when searching
            const adIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
            adIxColumn.forEach(cell => {
              cell.style.display = "";
            });
          } else if (!query) {
            // Hide Ad-IX column when search is cleared
            const adIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
            adIxColumn.forEach(cell => {
              cell.style.display = "none";
            });
          }
          break;
      }
    };

    // React instantly on typing
    input.addEventListener("input", filterRows);
    
    // Initialize IX-IDs on page load
    if (rows.length > 0) {
      const hasSearchQuery = input && input.value.trim();
      switch(config.ixType) {
        case 'track':
          // Always update Track-IX-IDs on page load (newest = 1)
          updateTrackIxIds();
          // Show Track-IX column when searching, even if toggle is not enabled
          if (hasSearchQuery) {
            const trackIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
            trackIxColumn.forEach(cell => {
              cell.style.display = "";
            });
          }
          break;
        case 'profile':
          // Always update Profile-IX-IDs on page load (newest = 1)
          updateProfileIxIds();
          // Show Profile-IX column when searching, even if toggle is not enabled
          if (hasSearchQuery) {
            const profileIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
            profileIxColumn.forEach(cell => {
              cell.style.display = "";
            });
          }
          break;
        case 'live':
          // Always update Live-IX-IDs on page load (newest = 1)
          updateLiveIxIds();
          // Show Live-IX column when searching, even if toggle is not enabled
          if (hasSearchQuery) {
            const liveIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
            liveIxColumn.forEach(cell => {
              cell.style.display = "";
            });
          }
          break;
        case 'ad':
          // Always update Ad-IX-IDs on page load (newest = 1)
          updateAdIxIds();
          // Show Ad-IX column when searching, even if toggle is not enabled
          if (hasSearchQuery) {
            const adIxColumn = document.querySelectorAll(".ix-id-header, .ix-id-cell");
            adIxColumn.forEach(cell => {
              cell.style.display = "";
            });
          }
          break;
      }
    }
  });
});
