// Dashboard Navigation Functionality
document.addEventListener('DOMContentLoaded', function() {
    // Only tab buttons with a target section (exclude external links e.g. Live Metricz)
    const navTabs = document.querySelectorAll('.nav-tab[data-section]');

    function allSections() {
        return document.querySelectorAll('.dashboard-section');
    }

    // Function to show a specific section
    function showSection(sectionId) {
        if (!sectionId) {
            return;
        }

        // Always query live DOM — lazy-loaded network terminal replaces its node after load
        allSections().forEach((section) => {
            section.classList.remove('active');
        });

        navTabs.forEach((tab) => {
            tab.classList.remove('active');
        });

        const targetSection = document.getElementById(sectionId);
        if (targetSection) {
            targetSection.classList.add('active');
        }

        const activeTab = document.querySelector(`.nav-tab[data-section="${sectionId}"]`);
        if (activeTab) {
            activeTab.classList.add('active');
        }

        localStorage.setItem('dashboardActiveSection', sectionId);

        try {
            const url = new URL(window.location.href);
            if (url.hash !== '#' + sectionId) {
                url.hash = sectionId;
                history.replaceState(null, '', url);
            }
        } catch (_err) {
            /* ignore */
        }
    }

    window.dashboardShowSection = showSection;

    navTabs.forEach((tab) => {
        tab.addEventListener('click', function() {
            showSection(this.getAttribute('data-section'));
        });
    });

    const hashSection = (window.location.hash || '').replace(/^#/, '');
    const savedSection = localStorage.getItem('dashboardActiveSection');
    const initialSection =
        (hashSection && document.getElementById(hashSection) && hashSection) ||
        (savedSection && document.getElementById(savedSection) && savedSection) ||
        'overview';
    showSection(initialSection);

    window.addEventListener('hashchange', function() {
        const sectionId = (window.location.hash || '').replace(/^#/, '');
        if (sectionId && document.getElementById(sectionId)) {
            showSection(sectionId);
        }
    });

    document.addEventListener('dashboard:network-terminal-loaded', function() {
        const current = localStorage.getItem('dashboardActiveSection');
        if (current) {
            showSection(current);
        }
        const i18n = window.McSiteI18n;
        const nt = document.getElementById('network-terminal');
        if (i18n && nt && typeof i18n.applyDataI18n === 'function') {
            i18n.applyDataI18n(i18n.catalog, nt);
        }
    });

    document.addEventListener('mc:locale-changed', function(e) {
        const catalog = (e.detail && e.detail.catalog) || (window.McSiteI18n && window.McSiteI18n.catalog);
        const nt = document.getElementById('network-terminal');
        if (catalog && nt && window.McSiteI18n) {
            window.McSiteI18n.applyDataI18n(catalog, nt);
        }
    });
    
    // Add smooth scrolling for internal navigation
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            const targetId = this.getAttribute('href').substring(1);
            const targetElement = document.getElementById(targetId);
            
            if (targetElement) {
                // Find which section contains this element
                const section = targetElement.closest('.dashboard-section');
                if (section) {
                    showSection(section.id);
                }
                
                // Smooth scroll to the element
                setTimeout(() => {
                    targetElement.scrollIntoView({
                        behavior: 'smooth',
                        block: 'start'
                    });
                }, 100);
            }
        });
    });
    
    // Add keyboard navigation
    document.addEventListener('keydown', function(e) {
        // Only handle keyboard navigation when not typing in input fields
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') {
            return;
        }
        
        const activeTab = document.querySelector('.nav-tab.active');
        const tabsArray = Array.from(navTabs);
        const currentIndex = tabsArray.indexOf(activeTab);
        
        if (e.key === 'ArrowLeft' && currentIndex > 0) {
            // Navigate to previous tab
            const prevTab = tabsArray[currentIndex - 1];
            const sectionId = prevTab.getAttribute('data-section');
            showSection(sectionId);
        } else if (e.key === 'ArrowRight' && currentIndex < tabsArray.length - 1) {
            // Navigate to next tab
            const nextTab = tabsArray[currentIndex + 1];
            const sectionId = nextTab.getAttribute('data-section');
            showSection(sectionId);
        }
    });
    
    // Add animation for stat cards when they come into view
    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };
    
    const observer = new IntersectionObserver(function(entries) {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.style.opacity = '1';
                entry.target.style.transform = 'translateY(0)';
            }
        });
    }, observerOptions);
    
    // Observe all stat cards
    document.querySelectorAll('.stat-card, .tier-card, .resource-card, .summary-card').forEach(card => {
        card.style.opacity = '0';
        card.style.transform = 'translateY(20px)';
        card.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
        observer.observe(card);
    });
    
    // Add hover effects for interactive elements
    document.querySelectorAll('.stat-card, .tier-card, .resource-card, .engagement-item, .activity-item').forEach(element => {
        element.addEventListener('mouseenter', function() {
            this.style.transform = 'translateY(-5px) scale(1.02)';
        });
        
        element.addEventListener('mouseleave', function() {
            this.style.transform = 'translateY(0) scale(1)';
        });
    });
    
    // Add click feedback for navigation tabs (ripple)
    document.querySelectorAll('.nav-tab[data-section]').forEach(tab => {
        tab.addEventListener('click', function() {
            // Create ripple effect
            const ripple = document.createElement('span');
            ripple.style.position = 'absolute';
            ripple.style.width = '20px';
            ripple.style.height = '20px';
            ripple.style.background = 'rgba(255, 255, 255, 0.5)';
            ripple.style.borderRadius = '50%';
            ripple.style.transform = 'translate(-50%, -50%)';
            ripple.style.pointerEvents = 'none';
            ripple.style.animation = 'ripple 0.6s ease-out';
            
            const rect = this.getBoundingClientRect();
            ripple.style.left = (event.clientX - rect.left) + 'px';
            ripple.style.top = (event.clientY - rect.top) + 'px';
            
            this.style.position = 'relative';
            this.style.overflow = 'hidden';
            this.appendChild(ripple);
            
            setTimeout(() => {
                ripple.remove();
            }, 600);
        });
    });
    
    // Add CSS for ripple animation
    const style = document.createElement('style');
    style.textContent = `
        @keyframes ripple {
            to {
                width: 100px;
                height: 100px;
                opacity: 0;
            }
        }
    `;
    document.head.appendChild(style);
    
    function i18nFormat(key, fallback, vars) {
        const i18n = window.McSiteI18n;
        if (!i18n || typeof i18n.t !== 'function') {
            return Object.keys(vars || {}).reduce(function (text, name) {
                return text.replace('{' + name + '}', String(vars[name]));
            }, fallback);
        }
        const tpl = i18n.t(key, fallback);
        if (typeof i18n.formatMsg === 'function') {
            return i18n.formatMsg(tpl, vars);
        }
        return Object.keys(vars || {}).reduce(function (text, name) {
            return text.replace('{' + name + '}', String(vars[name]));
        }, tpl);
    }

    // Live online-user count from server
    async function refreshPresence() {
        try {
            const res = await fetch('/api/dashboard/presence', {
                credentials: 'same-origin',
                headers: {Accept: 'application/json'},
            });
            if (!res.ok) return;
            const data = await res.json();
            const online = Number(data.online_users) || 0;
            document.querySelectorAll('[data-presence="online-count"]').forEach((el) => {
                el.textContent = String(online);
            });
            const badge = document.querySelector('[data-presence="online-badge"]');
            if (badge) {
                badge.textContent = i18nFormat('dashboard.stat.online', '+{count} online', {count: online});
            }
            document.querySelectorAll('[data-presence="users-online-label"]').forEach((el) => {
                el.textContent = i18nFormat('dashboard.activity.users_online', '{count} users online', {count: online});
            });
        } catch (err) {
            console.warn('Presence refresh failed', err);
        }
    }

    refreshPresence();
    setInterval(refreshPresence, 30000);
    
    // Subtle pulse on stat badges while polling
    function pulsePresenceBadges() {
        document.querySelectorAll('[data-presence="online-badge"], [data-presence="online-count"]').forEach((element) => {
            element.style.animation = 'pulse 2s ease-in-out';
            setTimeout(() => {
                element.style.animation = '';
            }, 2000);
        });
    }
    
    setInterval(pulsePresenceBadges, 30000);
    
    // Add pulse animation
    const pulseStyle = document.createElement('style');
    pulseStyle.textContent = `
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.7; }
        }
    `;
    document.head.appendChild(pulseStyle);
    
    console.log('Dashboard initialized successfully!');
});
