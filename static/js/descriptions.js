document.getElementById('searchInput').addEventListener('keyup', function () {
    const filter = this.value.toLowerCase();
    const rows = document.querySelectorAll('#tracksTable tr');

    rows.forEach(row => {
        const description = row.cells[1]?.innerText.toLowerCase() || "";
        const artist = row.cells[2]?.innerText.toLowerCase() || "";
        const title = row.cells[3]?.innerText.toLowerCase() || "";

        if (description.includes(filter) || artist.includes(filter) || title.includes(filter)) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    });
});