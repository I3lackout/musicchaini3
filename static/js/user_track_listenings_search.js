document.addEventListener("DOMContentLoaded", () => {
  console.log("🔍 User track listenings search script loaded");

  const searchInput = document.querySelector("#userTrackListeningsSearchForm input[name='search_query']");
  const table = document.querySelector("table.table-container");
  
  console.log("🔍 Search input found:", !!searchInput);
  console.log("🔍 Table found:", !!table);
  
  if (searchInput && table) {
    // Always show IX-ID column
    const showIxIdColumn = () => {
      const ixIdHeader = table.querySelector(".ix-id-header");
      const ixIdCells = table.querySelectorAll(".ix-id-cell");
      if (ixIdHeader) ixIdHeader.style.display = "";
      ixIdCells.forEach(cell => cell.style.display = "");
    };
    showIxIdColumn();
    
    const tbody = table.querySelector("tbody");
    const rows = tbody ? Array.from(tbody.querySelectorAll("tr")) : [];
    console.log("🔍 Rows found:", rows.length);
    const normalize = (v) => (v || "").toLowerCase();

    // Parse reward value from text (e.g., "💎+0.1234567890 McCC" -> 0.1234567890)
    const parseReward = (text) => {
      const match = text.match(/[-+]?[\d.]+/);
      return match ? parseFloat(match[0]) : 0;
    };

    // Update totals section based on visible rows
    const updateTotals = (visibleRows) => {
      let listenerFuel = 0, listenerGas = 0, listenerMccc = 0;
      let creatorFuel = 0, creatorGas = 0, creatorMccc = 0;
      
      visibleRows.forEach((row) => {
        const cells = row.querySelectorAll("td");
        
        // Parse listener rewards from column 3 (Activist Balance)
        const listenerBalanceText = cells[3]?.textContent || "";
        const listenerMcccMatch = listenerBalanceText.match(/💎[+-]?([\d.]+)/);
        const listenerGasMatch = listenerBalanceText.match(/🛢️[+-]?([\d.]+)/);
        const listenerFuelMatch = listenerBalanceText.match(/⛽[+-]?([\d.]+)/);
        
        if (listenerMcccMatch) listenerMccc += parseFloat(listenerMcccMatch[1]);
        if (listenerGasMatch) listenerGas += parseFloat(listenerGasMatch[1]);
        if (listenerFuelMatch) listenerFuel += parseFloat(listenerFuelMatch[1]);
        
        // Parse creator rewards from column 10 (Artist Balance)
        const creatorBalanceText = cells[10]?.textContent || "";
        const creatorMcccMatch = creatorBalanceText.match(/💎[+-]?([\d.]+)/);
        const creatorGasMatch = creatorBalanceText.match(/🛢️[+-]?([\d.]+)/);
        const creatorFuelMatch = creatorBalanceText.match(/⛽[+-]?([\d.]+)/);
        
        if (creatorMcccMatch) creatorMccc += parseFloat(creatorMcccMatch[1]);
        if (creatorGasMatch) creatorGas += parseFloat(creatorGasMatch[1]);
        if (creatorFuelMatch) creatorFuel += parseFloat(creatorFuelMatch[1]);
      });
      
      // Update totals section in DOM
      const totalsSection = document.querySelector("ul#Desktop.style-d");
      if (totalsSection) {
        const listenerFuelEl = totalsSection.querySelector("li.b-r-c-fuel span.p-c-fuel");
        const listenerGasEl = totalsSection.querySelector("li.b-r-c-gas span.p-c-gas");
        const listenerMcccEl = totalsSection.querySelector("li.b-r-c-mccc span.p-c-mccc");
        const creatorFuelEl = totalsSection.querySelectorAll("li.b-r-c-fuel span.p-c-fuel")[1];
        const creatorGasEl = totalsSection.querySelectorAll("li.b-r-c-gas span.p-c-gas")[1];
        const creatorMcccEl = totalsSection.querySelectorAll("li.b-r-c-mccc span.p-c-mccc")[1];
        
        if (listenerFuelEl) listenerFuelEl.textContent = `${listenerFuel.toFixed(13)} FUEL`;
        if (listenerGasEl) listenerGasEl.textContent = `+${listenerGas.toFixed(13)} GAS`;
        if (listenerMcccEl) listenerMcccEl.textContent = `${listenerMccc.toFixed(13)} McCC`;
        if (creatorFuelEl) creatorFuelEl.textContent = `+${creatorFuel.toFixed(13)} FUEL`;
        if (creatorGasEl) creatorGasEl.textContent = `${creatorGas.toFixed(13)} GAS`;
        if (creatorMcccEl) creatorMcccEl.textContent = `+${creatorMccc.toFixed(13)} McCC`;
      }
      
      console.log(`🔍 Updated totals - Listener: FUEL=${listenerFuel}, GAS=${listenerGas}, McCC=${listenerMccc}`);
    };

    const filterRows = () => {
      const query = normalize(searchInput.value.trim());
      console.log("🔍 Filtering for query:", query);

      let visibleCount = 0;
      const visibleRows = [];
      
      rows.forEach((row) => {
        const cells = row.querySelectorAll("td");
        // Get specific fields: genre, activist name (listener), creator name (artist), trackname
        const activistName = normalize(cells[2]?.textContent || "");
        const creatorName = normalize(cells[9]?.textContent || "");
        const trackName = normalize(cells[11]?.textContent || "");
        const genre = normalize(cells[12]?.textContent || "");
        
        // Combine all searchable fields
        const combined = `${activistName} ${creatorName} ${trackName} ${genre}`.trim();
        const visible = !query || combined.includes(query);
        row.style.display = visible ? "" : "none";
        if (visible) {
          visibleCount++;
          visibleRows.push(row);
        }
      });
      
      console.log(`🔍 Showing ${visibleCount} of ${rows.length} rows`);
      
      // Always show IX-ID column after filtering
      showIxIdColumn();
      
      // Update totals based on visible rows
      updateTotals(visibleRows);
    };

    searchInput.addEventListener("input", filterRows);
    
    // Initial filter in case there's a pre-filled search
    const initialQuery = normalize(searchInput.value.trim());
    if (initialQuery) {
      filterRows();
    } else {
      // If no initial query, show IX-ID and calculate totals for all rows
      showIxIdColumn();
      updateTotals(rows);
    }
  } else {
    console.log("🔍 Search initialization failed - missing elements");
  }
});
