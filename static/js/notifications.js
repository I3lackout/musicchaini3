function markAsRead(element, event) {
    if (!element) return;
    const notifId = element.dataset.id;
    const isClaim = element.dataset.isClaim === 'true';

    // If an inner link or button was clicked, let its native link behavior happen
    if (event && event.target && event.target.closest('a, button')) {
        // Still mark as read
        if (notifId) {
            fetch(`/notification/${notifId}/read`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            }).catch(() => {});
            element.classList.remove('unread');
        }
        return;
    }

    if (notifId) {
        fetch(`/notification/${notifId}/read`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        })
        .then(response => {
            if (response.ok) {
                element.classList.remove('unread');
            }
        })
        .catch(() => {});
    }

    // If it's an eligible claim system alert, navigate to /cash
    if (isClaim) {
        window.location.href = '/cash';
    }
}

window.switchNotifTab = function (activeTab) {
    if (!activeTab) return;
    const tablist = activeTab.closest('.notif-inbox-tabs');
    if (!tablist) return;
    const tabs = Array.from(tablist.querySelectorAll('.notif-tab'));
    const items = Array.from(document.querySelectorAll('#notif-inbox-list .notification'));

    const activeChannel = activeTab.dataset.channel || 'all';
    const activeDirection = activeTab.dataset.direction || 'all';

    tabs.forEach((btn) => {
        const isActive = btn === activeTab;
        btn.classList.toggle('active', isActive);
        btn.setAttribute('aria-selected', isActive ? 'true' : 'false');
    });

    items.forEach((el) => {
        const ch = el.dataset.channel || 'messages';
        const dir = el.dataset.direction || '';
        let visible = true;
        if (activeChannel !== 'all' && ch !== activeChannel) {
            visible = false;
        }
        if (visible && activeChannel === 'messages' && activeDirection !== 'all') {
            visible = dir === activeDirection;
        }
        el.classList.toggle('hidden-by-filter', !visible);
        el.style.display = visible ? '' : 'none';
        const next = el.nextElementSibling;
        if (next && next.tagName === 'HR') {
            next.style.display = visible ? '' : 'none';
        }
    });
};

if (!window.__notifTabsBound) {
    window.__notifTabsBound = true;
    document.addEventListener('click', function (event) {
        const activeTab = event.target && event.target.closest('.notif-inbox-tabs .notif-tab');
        if (!activeTab) return;
        window.switchNotifTab(activeTab);
    });
}
