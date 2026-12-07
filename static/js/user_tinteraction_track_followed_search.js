document.addEventListener("DOMContentLoaded", () => {
  console.log("🔍 User TInteraction track followed search script loaded");

  const searchInput = document.querySelector("#musicchainSearchForm input[name='search_query']");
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

    // Update totals section based on visible rows
    const updateTotals = (visibleRows) => {
      let entriesCount = 0;
      let quantityTotal = 0;
      let listenerMccc = 0, listenerFuel = 0, listenerGas = 0;
      let creatorMccc = 0, creatorFuel = 0, creatorGas = 0;
      let chainMccc = 0, chainFuel = 0, chainGas = 0;
      
      visibleRows.forEach((row) => {
        const cells = row.querySelectorAll("td");
        entriesCount++;
        
        // Parse quantity from column 2
        const quantityText = cells[2]?.textContent || "";
        const quantityMatch = quantityText.match(/[-+]?[\d.]+/);
        if (quantityMatch) quantityTotal += parseFloat(quantityMatch[0]);
        
        // Parse listener rewards from columns 3, 4, 5
        const listenerMcccText = cells[3]?.textContent || "";
        const listenerFuelText = cells[4]?.textContent || "";
        const listenerGasText = cells[5]?.textContent || "";
        
        if (listenerMcccText) listenerMccc += parseFloat(listenerMcccText);
        if (listenerFuelText) listenerFuel += parseFloat(listenerFuelText);
        if (listenerGasText) listenerGas += parseFloat(listenerGasText);
        
        // Parse creator rewards from columns 6, 7, 8
        const creatorMcccText = cells[6]?.textContent || "";
        const creatorFuelText = cells[7]?.textContent || "";
        const creatorGasText = cells[8]?.textContent || "";
        
        if (creatorMcccText) creatorMccc += parseFloat(creatorMcccText);
        if (creatorFuelText) creatorFuel += parseFloat(creatorFuelText);
        if (creatorGasText) creatorGas += parseFloat(creatorGasText);
        
        // Parse chain rewards from columns 9, 10, 11
        const chainMcccText = cells[9]?.textContent || "";
        const chainFuelText = cells[10]?.textContent || "";
        const chainGasText = cells[11]?.textContent || "";
        
        if (chainMcccText) chainMccc += parseFloat(chainMcccText);
        if (chainFuelText) chainFuel += parseFloat(chainFuelText);
        if (chainGasText) chainGas += parseFloat(chainGasText);
      });
      
      // Update totals section in DOM
      const summarySection = document.querySelector("ul.li-orange-mono");
      if (summarySection) {
        const entriesEl = summarySection.querySelector("li.p-c-green span.p-c-green.underlined");
        const quantityEl = summarySection.querySelector("li.p-c-yellow span.p-c-yellow.underlined");
        const listenerMcccEl = summarySection.querySelector("li.mccc-c span.mccc-c-span");
        const listenerFuelEl = summarySection.querySelector("li.fuel-c span.fuel-c-span");
        const listenerGasEl = summarySection.querySelector("li.gas-c span.gas-c-span");
        const creatorMcccEl = summarySection.querySelectorAll("li.mccc-c span.mccc-c-span")[1];
        const creatorFuelEl = summarySection.querySelectorAll("li.fuel-c span.fuel-c-span")[1];
        const creatorGasEl = summarySection.querySelectorAll("li.gas-c span.gas-c-span")[1];
        const chainMcccEl = summarySection.querySelectorAll("li.mccc-c span.mccc-c-span")[2];
        const chainFuelEl = summarySection.querySelectorAll("li.fuel-c span.fuel-c-span")[2];
        const chainGasEl = summarySection.querySelectorAll("li.gas-c span.gas-c-span")[2];
        
        if (entriesEl) entriesEl.textContent = entriesCount;
        if (quantityEl) quantityEl.textContent = quantityTotal;
        if (listenerMcccEl) listenerMcccEl.textContent = listenerMccc.toFixed(10);
        if (listenerFuelEl) listenerFuelEl.textContent = listenerFuel.toFixed(10);
        if (listenerGasEl) listenerGasEl.textContent = listenerGas.toFixed(10);
        if (creatorMcccEl) creatorMcccEl.textContent = creatorMccc.toFixed(10);
        if (creatorFuelEl) creatorFuelEl.textContent = creatorFuel.toFixed(10);
        if (creatorGasEl) creatorGasEl.textContent = creatorGas.toFixed(10);
        if (chainMcccEl) chainMcccEl.textContent = chainMccc.toFixed(10);
        if (chainFuelEl) chainFuelEl.textContent = chainFuel.toFixed(10);
        if (chainGasEl) chainGasEl.textContent = chainGas.toFixed(10);
      }
      
      console.log(`🔍 Updated totals - Entries: ${entriesCount}, Quantity: ${quantityTotal}`);
    };

    const filterRows = () => {
      const query = normalize(searchInput.value.trim());
      console.log("🔍 Filtering for query:", query);

      let visibleCount = 0;
      const visibleRows = [];
      
      rows.forEach((row) => {
        const cells = row.querySelectorAll("td");
        // Get specific fields: timestamp, ix-id, quantity
        const timestamp = normalize(cells[1]?.textContent || "");
        const ixId = normalize(cells[0]?.querySelector('.ix-id-badge')?.textContent || "");
        const quantity = normalize(cells[2]?.textContent || "");
        
        // Combine all searchable fields
        const combined = `${timestamp} ${ixId} ${quantity}`.trim();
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
