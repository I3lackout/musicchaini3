function toggleTx(id) {
    const el = document.getElementById("tx-" + id);
    if (el) {
        el.style.display = (el.style.display === "none") ? "block" : "none";
    }
}

document.addEventListener('DOMContentLoaded', () => {
    const searchInput = document.getElementById('blockSearch');
    const searchBtn = document.getElementById('executeSearch');
    const filterButtons = document.querySelectorAll('.filter-btn');
    const blocks = document.querySelectorAll('.block');
    const scrollTopBtn = document.getElementById('scrollTopBtn');
    const scrollBottomBtn = document.getElementById('scrollBottomBtn');
    const categoryPills = document.querySelectorAll('.category-filter-pill, .category-summary-pill');

    // Make all field filters active initially
    filterButtons.forEach(btn => btn.classList.add('active'));

    // Scroll to bottom
    if (scrollBottomBtn) {
        scrollBottomBtn.addEventListener('click', () => {
            const lastBlock = document.querySelector('#unified-blockchain-list > .block:last-of-type') || document.querySelector('.block:last-of-type');
            if (lastBlock) lastBlock.scrollIntoView({ behavior: 'smooth', block: 'end' });
        });
    }

    // Scroll to top
    if (scrollTopBtn) {
        scrollTopBtn.addEventListener('click', () => {
            window.scrollTo({ top: 0, behavior: 'smooth' });
        });

        // Show/hide Top button dynamically
        window.addEventListener('scroll', () => {
            const visible = window.scrollY > 200;
            scrollTopBtn.style.opacity = visible ? '1' : '0';
            scrollTopBtn.style.pointerEvents = visible ? 'auto' : 'none';
        });
    }

    // Toggle active search filters
    filterButtons.forEach(btn => {
        btn.addEventListener('click', () => btn.classList.toggle('active'));
    });

    // Helper to extract field value safely from data-* attributes
    function getFieldValue(block, field) {
        if (field === 'transactions') {
            return block.getAttribute('data-search-index') || block.dataset.searchIndex || '';
        }
        const attrVal = block.getAttribute('data-' + field);
        if (attrVal !== null) return attrVal;
        const camel = field.replace(/-([a-z])/g, (_, letter) => letter.toUpperCase());
        return block.dataset[camel] || '';
    }

    // Client-side search and filtering
    function performSearch() {
        if (!searchInput) return;
        const query = searchInput.value.toLowerCase().trim();
        const activeFields = [...filterButtons]
            .filter(b => b.classList.contains('active'))
            .map(b => b.dataset.field);

        let matchCount = 0;
        blocks.forEach(block => {
            // Skip utility bar, pagination, and summary container
            if (block.id === 'utility-bar' || block.id === 'pagination-controls' || block.id === 'block-summary') {
                return;
            }

            let match = false;
            for (const field of activeFields) {
                const val = (getFieldValue(block, field) || '').toLowerCase();
                if (val.includes(query)) {
                    match = true;
                    break;
                }
            }

            // Also check hash and text content
            if (!match && query) {
                const hashVal = (block.getAttribute('data-block-hash') || block.id || '').toLowerCase();
                if (hashVal.includes(query)) {
                    match = true;
                }
            }

            if (query === '' || match) {
                block.style.display = '';
                if (query !== '') {
                    block.classList.add('highlighted');
                    matchCount++;
                } else {
                    block.classList.remove('highlighted');
                }
            } else {
                block.style.display = 'none';
                block.classList.remove('highlighted');
            }
        });
    }

    // Category click handler: Click any category to find everything we have there across the blockchain
    categoryPills.forEach(pill => {
        pill.addEventListener('click', (e) => {
            const category = pill.getAttribute('data-category');
            if (!category) return; // Allow normal link navigation for 'reset_filter'

            // Prevent default link jump only if we want to set and submit via search form
            e.preventDefault();
            if (searchInput) {
                searchInput.value = category;
                const searchForm = searchInput.closest('form');
                if (searchForm) {
                    searchForm.submit();
                    return;
                }
            }
            // Fallback: Navigate directly to query URL
            const targetUrl = pill.getAttribute('href');
            if (targetUrl) {
                window.location.href = targetUrl;
            }
        });
    });

    // Run search on button click
    if (searchBtn) {
        searchBtn.addEventListener('click', (e) => {
            const form = searchBtn.closest('form');
            if (form) {
                form.submit();
            } else {
                performSearch();
            }
        });
    }

    // Run search on Enter key
    if (searchInput) {
        searchInput.addEventListener('keypress', e => {
            if (e.key === 'Enter') {
                const form = searchInput.closest('form');
                if (form) {
                    form.submit();
                } else {
                    e.preventDefault();
                    performSearch();
                }
            }
        });
    }

    // 🎯 View~Point: Direct Anchor & Hash Navigation
    function scrollToViewPoint() {
        const rawHash = window.location.hash.replace(/^#/, '').trim();
        if (!rawHash) return;

        // Try exact id, block-id, or data-block-hash match
        let targetEl = document.getElementById(rawHash) ||
                       document.getElementById('block-' + rawHash) ||
                       document.querySelector(`[data-block-hash="${rawHash}"]`) ||
                       document.querySelector(`[data-block-id="${rawHash}"]`);

        // Also try clean hash without 'block-' prefix
        if (!targetEl && rawHash.startsWith('block-')) {
            const cleanHash = rawHash.replace(/^block-/, '');
            targetEl = document.querySelector(`[data-block-hash="${cleanHash}"]`) ||
                       document.getElementById(cleanHash);
        }

        if (targetEl) {
            targetEl.style.display = '';
            setTimeout(() => {
                targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
                targetEl.classList.add('target-viewpoint-pulse');

                // Auto-expand any details in target block
                targetEl.querySelectorAll('details').forEach(d => { d.open = true; });

                // Remove pulse after 4 seconds
                setTimeout(() => {
                    targetEl.classList.remove('target-viewpoint-pulse');
                }, 4000);
            }, 300);
        }
    }

    scrollToViewPoint();
    window.addEventListener('hashchange', scrollToViewPoint);
});
