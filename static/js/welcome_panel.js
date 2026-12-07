// Welcome Panel JavaScript
class WelcomePanel {
    constructor() {
        this.currentStep = 0;
        this.totalSteps = 3;
        this.autoPlayInterval = null;
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.startAutoPlay();
        this.addInteractiveElements();
        this.createParticleEffects();
    }

    setupEventListeners() {
        // Start journey button
        const startBtn = document.querySelector('.primary-btn');
        if (startBtn) {
            startBtn.addEventListener('click', () => this.startJourney());
        }

        // Skip welcome link
        const skipLink = document.querySelector('a[onclick="skipWelcome()"]');
        if (skipLink) {
            skipLink.addEventListener('click', (e) => {
                e.preventDefault();
                this.skipWelcome();
            });
        }

        // Progress dots
        const dots = document.querySelectorAll('.dot');
        dots.forEach((dot, index) => {
            dot.addEventListener('click', () => this.goToStep(index));
        });

        // Feature cards hover effects
        const featureCards = document.querySelectorAll('.feature-card');
        featureCards.forEach(card => {
            card.addEventListener('mouseenter', () => this.animateFeatureCard(card));
            card.addEventListener('mouseleave', () => this.resetFeatureCard(card));
        });

        // Mouse move parallax effect
        document.addEventListener('mousemove', (e) => this.handleMouseMove(e));
    }

    startAutoPlay() {
        this.autoPlayInterval = setInterval(() => {
            this.currentStep = (this.currentStep + 1) % this.totalSteps;
            this.updateProgressDots();
            this.updateContent();
        }, 5000);
    }

    goToStep(step) {
        this.currentStep = step;
        this.updateProgressDots();
        this.updateContent();
        this.resetAutoPlay();
    }

    updateProgressDots() {
        const dots = document.querySelectorAll('.dot');
        dots.forEach((dot, index) => {
            dot.classList.toggle('active', index === this.currentStep);
        });
    }

    updateContent() {
        const titles = [
            "Welcome to the Future of Music",
            "Decentralized Music Streaming", 
            "Join the Music Revolution"
        ];
        
        const subtitles = [
            "Experience music like never before on the blockchain",
            "Own your music collection with true ownership",
            "Be part of the next generation of music lovers"
        ];

        const titleElement = document.querySelector('.welcome-title');
        const subtitleElement = document.querySelector('.welcome-subtitle');

        if (titleElement && subtitleElement) {
            // Fade out
            titleElement.style.opacity = '0';
            subtitleElement.style.opacity = '0';

            setTimeout(() => {
                titleElement.textContent = titles[this.currentStep];
                subtitleElement.textContent = subtitles[this.currentStep];
                
                // Fade in
                titleElement.style.opacity = '1';
                subtitleElement.style.opacity = '1';
            }, 300);
        }
    }

    resetAutoPlay() {
        if (this.autoPlayInterval) {
            clearInterval(this.autoPlayInterval);
            this.startAutoPlay();
        }
    }

    animateFeatureCard(card) {
        card.style.transform = 'translateY(-10px) scale(1.02)';
        card.style.boxShadow = '0 20px 40px rgba(0, 0, 0, 0.15)';
        
        // Animate icon
        const icon = card.querySelector('.feature-icon');
        if (icon) {
            icon.style.transform = 'scale(1.2) rotate(10deg)';
        }
    }

    resetFeatureCard(card) {
        card.style.transform = 'translateY(-5px) scale(1)';
        card.style.boxShadow = '0 15px 30px rgba(0, 0, 0, 0.1)';
        
        // Reset icon
        const icon = card.querySelector('.feature-icon');
        if (icon) {
            icon.style.transform = 'scale(1) rotate(0deg)';
        }
    }

    handleMouseMove(e) {
        const x = e.clientX / window.innerWidth;
        const y = e.clientY / window.innerHeight;

        // Parallax effect for floating elements
        const floatingDiscs = document.querySelectorAll('.floating-disc');
        floatingDiscs.forEach((disc, index) => {
            const speed = (index + 1) * 10;
            disc.style.transform = `translate(${x * speed}px, ${y * speed}px)`;
        });

        // Parallax for sound waves
        const soundWaves = document.querySelectorAll('.sound-wave');
        soundWaves.forEach((wave, index) => {
            const speed = (index + 1) * 5;
            wave.style.transform = `translate(calc(-50% + ${x * speed}px), calc(-50% + ${y * speed}px))`;
        });
    }

    createParticleEffects() {
        const container = document.querySelector('.welcome-container');
        if (!container) return;

        // Create interactive music notes on click
        container.addEventListener('click', (e) => {
            if (e.target.closest('.welcome-panel')) return;
            
            this.createMusicNote(e.clientX, e.clientY);
        });
    }

    createMusicNote(x, y) {
        const note = document.createElement('div');
        note.className = 'interactive-note';
        note.textContent = ['♪', '♫', '♬', '♩'][Math.floor(Math.random() * 4)];
        note.style.cssText = `
            position: fixed;
            left: ${x}px;
            top: ${y}px;
            font-size: 2rem;
            color: rgba(255, 255, 255, 0.8);
            pointer-events: none;
            z-index: 1000;
            animation: noteFloat 2s ease-out forwards;
        `;

        document.body.appendChild(note);

        // Remove after animation
        setTimeout(() => note.remove(), 2000);
    }

    startJourney() {
        // Add loading animation
        const btn = document.querySelector('.primary-btn');
        if (btn) {
            btn.innerHTML = '<span class="btn-text">Preparing Your Experience...</span><div class="btn-spinner"></div>';
            btn.disabled = true;
            
            // Add spinner styles
            const style = document.createElement('style');
            style.textContent = `
                .btn-spinner {
                    display: inline-block;
                    width: 16px;
                    height: 16px;
                    border: 2px solid rgba(255, 255, 255, 0.3);
                    border-top: 2px solid white;
                    border-radius: 50%;
                    animation: spin 1s linear infinite;
                    margin-left: 8px;
                }
                @keyframes spin {
                    0% { transform: rotate(0deg); }
                    100% { transform: rotate(360deg); }
                }
                @keyframes noteFloat {
                    0% {
                        transform: translateY(0) scale(1);
                        opacity: 1;
                    }
                    100% {
                        transform: translateY(-100px) scale(0.5);
                        opacity: 0;
                    }
                }
            `;
            document.head.appendChild(style);
        }

        // Simulate loading and redirect
        setTimeout(() => {
            this.redirectToApp();
        }, 2000);
    }

    skipWelcome() {
        // Add fade out animation
        document.querySelector('.welcome-panel').style.animation = 'fadeOut 0.5s ease-out forwards';
        
        setTimeout(() => {
            // Continue as guest - redirect to disclaimer
            window.location.href = '/disclaimer';
        }, 500);
    }

    redirectToApp() {
        // Start Your Journey - stochastic redirect
        const random = Math.random(); // 0.0 to 1.0
        
        if (random < 0.33) {
            // 33% chance - redirect to frontpage
            window.location.href = '/frontpage';
        } else if (random < 0.66) {
            // 33% chance - redirect to musicchain
            window.location.href = '/musicchain';
        } else {
            // 34% chance - redirect to analytics
            window.location.href = 'https://musicchaini3.com/user/guest/analytics';
        }
    }

    goToLogin() {
        console.log('goToLogin() called');
        try {
            // Add fade out animation
            const panel = document.querySelector('.welcome-panel');
            if (panel) {
                panel.style.animation = 'fadeOut 0.5s ease-out forwards';
            }
            
            setTimeout(() => {
                console.log('Redirecting to login...');
                // Redirect to login page
                window.location.href = '/login';
            }, 500);
        } catch (error) {
            console.error('Error in goToLogin:', error);
            // Fallback direct redirect
            window.location.href = '/login';
        }
    }

    // Add keyboard navigation
    setupKeyboardNavigation() {
        document.addEventListener('keydown', (e) => {
            switch(e.key) {
                case 'ArrowRight':
                    this.goToStep((this.currentStep + 1) % this.totalSteps);
                    break;
                case 'ArrowLeft':
                    this.goToStep((this.currentStep - 1 + this.totalSteps) % this.totalSteps);
                    break;
                case 'Enter':
                    this.startJourney();
                    break;
                case 'Escape':
                    this.skipWelcome();
                    break;
            }
        });
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    const welcomePanel = new WelcomePanel();
    
    // Make functions globally available for inline onclick handlers
    window.startJourney = () => welcomePanel.startJourney();
    window.skipWelcome = () => welcomePanel.skipWelcome();
    window.goToLogin = () => welcomePanel.goToLogin();
});

// Add fade out animation
const fadeOutStyle = document.createElement('style');
fadeOutStyle.textContent = `
    @keyframes fadeOut {
        0% { opacity: 1; transform: scale(1); }
        100% { opacity: 0; transform: scale(0.9); }
    }
`;
document.head.appendChild(fadeOutStyle);
