function handleSearch(event) {
    // Check if the Enter key is pressed
    if (event.key === "Enter") {
        var searchQuery = document.getElementById('search-query').value;

        // Trigger the search by updating the URL
        if (searchQuery) {
            window.location.href = `/creators/?search_query=${encodeURIComponent(searchQuery)}`;
        } else {
            window.location.href = `/creators/`; // Reset to base URL if input is empty
        }
    }
}
function triggerSearch() {
    var searchQuery = document.getElementById('search-query').value;

    if (searchQuery) {
        window.location.href = `/creators/?search_query=${encodeURIComponent(searchQuery)}`;
    } else {
        window.location.href = `/creators/`; // Reset to base URL if input is empty
    }
}
