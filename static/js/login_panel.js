// Login Panel JavaScript
class LoginPanel {
    constructor() {
        this.userData = null;
        this.animationIntervals = [];
        this.init();
    }

    init() {
        this.loadUserData();
        this.setupEventListeners();
        this.startAnimations();
        this.initializeCounters();
        this.setupKeyboardNavigation();
        this.createInteractiveEffects();
    }

    async loadUserData() {
        // Simulate loading user data (in real app, this would come from API)
        this.userData = {
            username: document.querySelector('.username')?.textContent || 'Guest',
            newTracks: 12,
            blockchainEntries: 5,
            notifications: 8,
            earnings: 47.83,
            topGenres: [
                { name: 'Electronic', icon: '🎹', count: 145 },
                { name: 'Hip Hop', icon: '🎤', count: 98 },
                { name: 'Rock', icon: '🎸', count: 76 },
                { name: 'Jazz', icon: '🎷', count: 54 }
            ],
            recentActivity: [
                { time: '2 hours ago', text: 'Uploaded new track "Summer Vibes"' },
                { time: '5 hours ago', text: 'Received 50 plays on "Night Drive"' },
                { time: '1 day ago', text: 'Collaboration request from DJ Phoenix' }
            ],
            insights: {
                listeningPattern: 'Peak hours: 8PM - 10PM',
                discoveryRate: '15 new artists this week',
                engagementScore: '92% above average'
            }
        };

        this.populateUserData();
    }

    populateUserData() {
        if (!this.userData) return;

        // Animate counters
        this.animateCounter('newTracksCount', this.userData.newTracks);
        this.animateCounter('blockchainCount', this.userData.blockchainEntries);
        this.animateCounter('notificationsCount', this.userData.notifications);
        this.animateEarnings('earningsCount', this.userData.earnings);

        // Populate genres
        this.populateGenres();

        // Populate activity
        this.populateActivity();

        // Populate insights
        this.populateInsights();
    }

    animateCounter(elementId, target) {
        const element = document.getElementById(elementId);
        if (!element) return;

        let current = 0;
        const increment = target / 50;
        const timer = setInterval(() => {
            current += increment;
            if (current >= target) {
                current = target;
                clearInterval(timer);
            }
            element.textContent = Math.floor(current);
        }, 30);

        this.animationIntervals.push(timer);
    }

    animateEarnings(elementId, target) {
        const element = document.getElementById(elementId);
        if (!element) return;

        let current = 0;
        const increment = target / 50;
        const timer = setInterval(() => {
            current += increment;
            if (current >= target) {
                current = target;
                clearInterval(timer);
            }
            element.textContent = `$${current.toFixed(2)}`;
        }, 30);

        this.animationIntervals.push(timer);
    }

    populateGenres() {
        const container = document.getElementById('topGenres');
        if (!container || !this.userData?.topGenres) return;

        container.innerHTML = '';
        this.userData.topGenres.forEach((genre, index) => {
            const genreCard = document.createElement('div');
            genreCard.className = 'genre-card';
            genreCard.style.animationDelay = `${index * 0.1}s`;
            genreCard.innerHTML = `
                <div class="genre-icon">${genre.icon}</div>
                <div class="genre-name">${genre.name}</div>
                <div class="genre-count">${genre.count} tracks</div>
            `;
            
            genreCard.addEventListener('click', () => this.handleGenreClick(genre));
            container.appendChild(genreCard);
        });
    }

    populateActivity() {
        const container = document.getElementById('activityTimeline');
        if (!container || !this.userData?.recentActivity) return;

        container.innerHTML = '';
        this.userData.recentActivity.forEach((activity, index) => {
            const activityItem = document.createElement('div');
            activityItem.className = 'activity-item';
            activityItem.style.animationDelay = `${index * 0.2}s`;
            activityItem.innerHTML = `
                <div class="activity-time">${activity.time}</div>
                <div class="activity-text">${activity.text}</div>
            `;
            container.appendChild(activityItem);
        });
    }

    populateInsights() {
        if (!this.userData?.insights) return;

        const patternElement = document.getElementById('listeningPattern');
        const discoveryElement = document.getElementById('discoveryRate');
        const engagementElement = document.getElementById('engagementScore');

        if (patternElement) patternElement.textContent = this.userData.insights.listeningPattern;
        if (discoveryElement) discoveryElement.textContent = this.userData.insights.discoveryRate;
        if (engagementElement) engagementElement.textContent = this.userData.insights.engagementScore;
    }

    setupEventListeners() {
        // Login form
        const loginForm = document.getElementById('loginForm');
        if (loginForm) {
            loginForm.addEventListener('submit', (e) => this.handleLogin(e));
        }

        // Password toggle
        const togglePassword = document.getElementById('togglePassword');
        const passwordInput = document.getElementById('password');
        if (togglePassword && passwordInput) {
            togglePassword.addEventListener('click', () => this.togglePassword());
        }

        // Stat cards click handlers
        const statCards = document.querySelectorAll('.stat-card');
        statCards.forEach(card => {
            card.addEventListener('click', () => this.handleStatClick(card));
        });

        // Insight cards hover effects
        const insightCards = document.querySelectorAll('.insight-card');
        insightCards.forEach(card => {
            card.addEventListener('mouseenter', () => this.animateInsightCard(card));
            card.addEventListener('mouseleave', () => this.resetInsightCard(card));
        });

        // Mouse move parallax
        document.addEventListener('mousemove', (e) => this.handleMouseMove(e));
    }

    handleLogin(e) {
        const password = document.getElementById('password').value;
        const rememberMe = document.getElementById('rememberMe').checked;

        if (!password) {
            e.preventDefault();
            this.showError('Please enter your password');
            return;
        }

        // Show loading but let form submit normally
        this.showLoading();
        // Form will submit normally with CSRF token
    }

    togglePassword() {
        const passwordInput = document.getElementById('password');
        const toggleBtn = document.getElementById('togglePassword');
        
        if (passwordInput.type === 'password') {
            passwordInput.type = 'text';
            toggleBtn.textContent = '🙈';
        } else {
            passwordInput.type = 'password';
            toggleBtn.textContent = '👁️';
        }
    }

    handleStatClick(card) {
        const statType = this.getStatType(card);
        this.showStatDetails(statType);
        
        // Add click animation
        card.style.transform = 'scale(0.95)';
        setTimeout(() => {
            card.style.transform = '';
        }, 150);
    }

    getStatType(card) {
        if (card.classList.contains('new-tracks')) return 'newTracks';
        if (card.classList.contains('blockchain-entries')) return 'blockchain';
        if (card.classList.contains('notifications')) return 'notifications';
        if (card.classList.contains('earnings')) return 'earnings';
        return 'unknown';
    }

    showStatDetails(statType) {
        const details = {
            newTracks: '12 new tracks from your favorite artists',
            blockchain: '5 new blockchain transactions verified',
            notifications: '8 new notifications waiting for you',
            earnings: '$47.83 earned from streaming royalties'
        };

        this.showToast(details[statType] || 'Details not available');
    }

    handleGenreClick(genre) {
        this.showToast(`Exploring ${genre.name}: ${genre.count} tracks`);
    }

    animateInsightCard(card) {
        card.style.transform = 'translateX(10px) scale(1.02)';
        card.style.boxShadow = '0 10px 25px rgba(0, 0, 0, 0.15)';
        
        const icon = card.querySelector('.insight-icon');
        if (icon) {
            icon.style.transform = 'scale(1.2) rotate(10deg)';
        }
    }

    resetInsightCard(card) {
        card.style.transform = 'translateX(5px) scale(1)';
        card.style.boxShadow = '0 5px 15px rgba(0, 0, 0, 0.1)';
        
        const icon = card.querySelector('.insight-icon');
        if (icon) {
            icon.style.transform = 'scale(1) rotate(0deg)';
        }
    }

    handleMouseMove(e) {
        const x = e.clientX / window.innerWidth;
        const y = e.clientY / window.innerHeight;

        // Parallax effect for floating elements
        const musicNotes = document.querySelectorAll('.music-note');
        musicNotes.forEach((note, index) => {
            const speed = (index + 1) * 10;
            note.style.transform = `translate(${x * speed}px, ${y * speed}px)`;
        });

        const blockchainNodes = document.querySelectorAll('.blockchain-node');
        blockchainNodes.forEach((node, index) => {
            const speed = (index + 1) * 5;
            node.style.transform = `translate(${x * speed}px, ${y * speed}px)`;
        });
    }

    startAnimations() {
        // Animate progress bars
        setTimeout(() => {
            this.animateProgressBars();
        }, 500);

        // Start notification bell animation
        this.startNotificationBell();

        // Start earnings sparkle
        this.startEarningsSparkle();
    }

    animateProgressBars() {
        const progressBars = document.querySelectorAll('.progress-bar');
        progressBars.forEach(bar => {
            const progress = Math.random() * 50 + 50; // 50-100%
            bar.style.setProperty('--progress', `${progress}%`);
        });
    }

    startNotificationBell() {
        const bell = document.getElementById('notificationBell');
        if (bell && this.userData?.notifications > 0) {
            bell.style.animation = 'bellRing 2s infinite ease-in-out';
        }
    }

    startEarningsSparkle() {
        const sparkle = document.querySelector('.earnings-sparkle');
        if (sparkle && this.userData?.earnings > 0) {
            sparkle.style.animation = 'sparkle 1.5s infinite ease-in-out';
        }
    }

    initializeCounters() {
        // Add hover effects to stat cards
        const statCards = document.querySelectorAll('.stat-card');
        statCards.forEach(card => {
            card.addEventListener('mouseenter', () => {
                const progressBar = card.querySelector('.progress-bar');
                if (progressBar) {
                    progressBar.style.animation = 'none';
                    setTimeout(() => {
                        progressBar.style.animation = 'progressGrow 1s ease-out';
                    }, 10);
                }
            });
        });
    }

    setupKeyboardNavigation() {
        document.addEventListener('keydown', (e) => {
            switch(e.key) {
                case 'Enter':
                    if (e.target.tagName === 'INPUT') {
                        document.getElementById('loginForm').dispatchEvent(new Event('submit'));
                    }
                    break;
                case 'Tab':
                    // Handle tab navigation
                    break;
                case 'Escape':
                    this.redirectToHome();
                    break;
            }
        });
    }

    createInteractiveEffects() {
        // Create ripple effect on button clicks
        const buttons = document.querySelectorAll('button');
        buttons.forEach(button => {
            button.addEventListener('click', (e) => this.createRipple(e, button));
        });

        // Add click effects to cards
        const cards = document.querySelectorAll('.stat-card, .genre-card, .insight-card');
        cards.forEach(card => {
            card.addEventListener('click', (e) => this.createRipple(e, card));
        });
    }

    createRipple(e, element) {
        const ripple = document.createElement('div');
        ripple.className = 'ripple';
        
        const rect = element.getBoundingClientRect();
        const size = Math.max(rect.width, rect.height);
        const x = e.clientX - rect.left - size / 2;
        const y = e.clientY - rect.top - size / 2;
        
        ripple.style.cssText = `
            position: absolute;
            width: ${size}px;
            height: ${size}px;
            left: ${x}px;
            top: ${y}px;
            background: rgba(255, 255, 255, 0.5);
            border-radius: 50%;
            transform: scale(0);
            animation: rippleEffect 0.6s ease-out;
            pointer-events: none;
        `;
        
        element.style.position = 'relative';
        element.style.overflow = 'hidden';
        element.appendChild(ripple);
        
        setTimeout(() => ripple.remove(), 600);
    }

    showLoading() {
        const overlay = document.getElementById('loadingOverlay');
        if (overlay) {
            overlay.classList.add('active');
        }
    }

    hideLoading() {
        const overlay = document.getElementById('loadingOverlay');
        if (overlay) {
            overlay.classList.remove('active');
        }
    }

    showError(message) {
        this.showToast(message, 'error');
    }

    showToast(message, type = 'info') {
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.textContent = message;
        toast.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            background: ${type === 'error' ? '#e74c3c' : '#3498db'};
            color: white;
            padding: 1rem 1.5rem;
            border-radius: 8px;
            box-shadow: 0 5px 15px rgba(0, 0, 0, 0.2);
            z-index: 1000;
            animation: slideInRight 0.3s ease-out;
        `;
        
        document.body.appendChild(toast);
        
        setTimeout(() => {
            toast.style.animation = 'slideOutRight 0.3s ease-out';
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }

    redirectToApp() {
        window.location.href = '/index';
    }

    redirectToHome() {
        window.location.href = '/';
    }

    // Cleanup
    cleanup() {
        this.animationIntervals.forEach(interval => clearInterval(interval));
    }
}

// Quick login functions
function quickLogin(method) {
    const loginPanel = window.loginPanelInstance;
    
    switch(method) {
        case 'fingerprint':
            loginPanel.showToast('Fingerprint authentication initiated...');
            setTimeout(() => loginPanel.redirectToApp(), 1500);
            break;
        case '2fa':
            loginPanel.showToast('Opening 2FA authentication...');
            setTimeout(() => window.location.href = '/2fa', 1000);
            break;
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.loginPanelInstance = new LoginPanel();
    
    // Make functions globally available
    window.quickLogin = quickLogin;
});

// Add ripple animation
const rippleStyle = document.createElement('style');
rippleStyle.textContent = `
    @keyframes rippleEffect {
        0% {
            transform: scale(0);
            opacity: 1;
        }
        100% {
            transform: scale(2);
            opacity: 0;
        }
    }
    
    @keyframes slideInRight {
        0% {
            transform: translateX(100%);
            opacity: 0;
        }
        100% {
            transform: translateX(0);
            opacity: 1;
        }
    }
    
    @keyframes slideOutRight {
        0% {
            transform: translateX(0);
            opacity: 1;
        }
        100% {
            transform: translateX(100%);
            opacity: 0;
        }
    }
`;
document.head.appendChild(rippleStyle);
