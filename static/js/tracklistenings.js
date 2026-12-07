document.addEventListener("DOMContentLoaded", function () {
    const searchInput = document.querySelector("input[name='search_query']");
    if (!searchInput) return;

    // Function to calculate and update rewards from visible rows
    function updateRewards() {
        const rows = document.querySelectorAll(".table-container tbody tr");
        let listenerFuel = 0, listenerGas = 0, listenerMccc = 0;
        let creatorFuel = 0, creatorGas = 0, creatorMccc = 0;
        let musicchainFuel = 0, musicchainGas = 0, musicchainMccc = 0;

        rows.forEach(row => {
            if (row.style.display !== "none" && !row.hidden) {
                listenerFuel += parseFloat(row.dataset.listenerFuel || 0);
                listenerGas += parseFloat(row.dataset.listenerGas || 0);
                listenerMccc += parseFloat(row.dataset.listenerMccc || 0);
                creatorFuel += parseFloat(row.dataset.creatorFuel || 0);
                creatorGas += parseFloat(row.dataset.creatorGas || 0);
                creatorMccc += parseFloat(row.dataset.creatorMccc || 0);
                musicchainFuel += parseFloat(row.dataset.musicchainFuel || 0);
                musicchainGas += parseFloat(row.dataset.musicchainGas || 0);
                musicchainMccc += parseFloat(row.dataset.musicchainMccc || 0);
            }
        });

        // Update reward display elements
        const listenerFuelEl = document.getElementById("listener-fuel");
        const listenerGasEl = document.getElementById("listener-gas");
        const listenerMcccEl = document.getElementById("listener-mccc");
        const creatorFuelEl = document.getElementById("creator-fuel");
        const creatorGasEl = document.getElementById("creator-gas");
        const creatorMcccEl = document.getElementById("creator-mccc");
        const musicchainFuelEl = document.getElementById("musicchain-fuel");
        const musicchainGasEl = document.getElementById("musicchain-gas");
        const musicchainMcccEl = document.getElementById("musicchain-mccc");

        if (listenerFuelEl) listenerFuelEl.textContent = listenerFuel.toFixed(10);
        if (listenerGasEl) listenerGasEl.textContent = listenerGas.toFixed(10);
        if (listenerMcccEl) listenerMcccEl.textContent = listenerMccc.toFixed(10);
        if (creatorFuelEl) creatorFuelEl.textContent = creatorFuel.toFixed(10);
        if (creatorGasEl) creatorGasEl.textContent = creatorGas.toFixed(10);
        if (creatorMcccEl) creatorMcccEl.textContent = creatorMccc.toFixed(10);
        if (musicchainFuelEl) musicchainFuelEl.textContent = musicchainFuel.toFixed(10);
        if (musicchainGasEl) musicchainGasEl.textContent = musicchainGas.toFixed(10);
        if (musicchainMcccEl) musicchainMcccEl.textContent = musicchainMccc.toFixed(10);
    }

    searchInput.addEventListener("input", function () {
        const filter = this.value.toLowerCase();
        const rows = document.querySelectorAll(".table-container tbody tr");

        rows.forEach(row => {
            const cells = row.cells;

            // Column indices based on listenings.html table structure:
            // 0: IX-ID (hidden), 1: Track-ID, 2: Listen ID, 3: Listener (username),
            // 4: Activist Balance, 5: User Given Listenings, 6: User Given Playtime,
            // 7: Track Total Listenings, 8: Unique Listeners, 9: Track Total Playtime,
            // 10: Creator Name, 11: Creator Balance, 12: Track Title (incl. Genre)
            const username = cells[3]?.innerText.toLowerCase() || "";
            const artist = cells[10]?.innerText.toLowerCase() || "";
            const trackTitle = cells[12]?.innerText.toLowerCase() || "";
            const genre = (row.dataset.genre || "").toLowerCase();

            if (filter === "" ||
                username.includes(filter) ||
                artist.includes(filter) ||
                trackTitle.includes(filter) ||
                genre.includes(filter)
            ) {
                row.style.display = "";
            } else {
                row.style.display = "none";
            }
        });

        // Update rewards after filtering
        updateRewards();
    });

    // Initial rewards calculation on page load
    updateRewards();
});
