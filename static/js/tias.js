document.addEventListener("DOMContentLoaded", function () {
    const searchInput = document.querySelector('.search-container');
    if (!searchInput) return;

    searchInput.addEventListener('keyup', function () {
        const filter = this.value.toLowerCase();
        const rows = document.querySelectorAll('.TrackLikeningsClass tbody tr');

        rows.forEach(row => {
            const cells = row.cells;
            const trackId = cells[0]?.innerText.toLowerCase() || "";
            const likedBy = cells[2]?.innerText.toLowerCase() || "";
            const artist = cells[3]?.innerText.toLowerCase() || "";
            const title = cells[6]?.innerText.toLowerCase() || "";
            const genre = cells[7]?.innerText.toLowerCase() || "";

            if (
                trackId.includes(filter) ||
                likedBy.includes(filter) ||
                artist.includes(filter) ||
                title.includes(filter) ||
                genre.includes(filter)
            ) {
                row.style.display = '';
            } else {
                row.style.display = 'none';
            }
        });
    });
});
