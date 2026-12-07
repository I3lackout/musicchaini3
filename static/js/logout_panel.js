// Logout Panel JavaScript
class LogoutPanel {
    constructor() {
        this.countdown = 10;
        this.countdownInterval = null;
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.startCountdown();
        this.addInteractiveElements();
        this.createSecurityEffects();
        this.setupKeyboardNavigation();
    }

    setupEventListeners() {
        // Return to home button
        const homeBtn = document.querySelector('.primary-btn');
        if (homeBtn) {
            homeBtn.addEventListener('click', () => this.returnToHome());
        }

        // Login again button
        const loginBtn = document.querySelector('.secondary-btn');
        if (loginBtn) {
            loginBtn.addEventListener('click', () => this.loginAgain());
        }

        // Security items hover effects
        const securityItems = document.querySelectorAll('.security-item');
        securityItems.forEach(item => {
            item.addEventListener('mouseenter', () => this.animateSecurityItem(item));
            item.addEventListener('mouseleave', () => this.resetSecurityItem(item));
        });

        // Click to pause countdown
        document.addEventListener('click', (e) => {
            if (e.target.closest('.logout-panel')) {
                this.pauseCountdown();
            }
        });

        // Mouse move parallax effect
        document.addEventListener('mousemove', (e) => this.handleMouseMove(e));
    }

    startCountdown() {
        this.countdownInterval = setInterval(() => {
            this.countdown--;
            this.updateCountdownDisplay();

            if (this.countdown <= 0) {
                this.redirectToHome();
            }
        }, 1000);
    }

    updateCountdownDisplay() {
        const countdownElement = document.getElementById('countdown');
        if (countdownElement) {
            countdownElement.textContent = this.countdown;
            
            // Add pulse effect when time is running out
            if (this.countdown <= 3) {
                countdownElement.style.color = '#e74c3c';
                countdownElement.style.animation = 'pulse 1s infinite';
            }
        }
    }

    pauseCountdown() {
        if (this.countdownInterval) {
            clearInterval(this.countdownInterval);
            this.countdownInterval = null;
            
            // Show resume message
            this.showResumeMessage();
        }
    }

    resumeCountdown() {
        if (!this.countdownInterval) {
            this.startCountdown();
            this.hideResumeMessage();
        }
    }

    showResumeMessage() {
        const existingMessage = document.querySelector('.resume-message');
        if (existingMessage) return;

        const message = document.createElement('div');
        message.className = 'resume-message';
        message.innerHTML = `
            <p>Countdown paused</p>
            <button onclick="logoutPanel.resumeCountdown()">Resume</button>
        `;
        message.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: rgba(0, 0, 0, 0.8);
            color: white;
            padding: 1rem 2rem;
            border-radius: 8px;
            text-align: center;
            z-index: 1000;
            animation: fadeIn 0.3s ease-out;
        `;

        document.body.appendChild(message);
    }

    hideResumeMessage() {
        const message = document.querySelector('.resume-message');
        if (message) {
            message.remove();
        }
    }

    animateSecurityItem(item) {
        item.style.transform = 'translateX(10px) scale(1.02)';
        item.style.boxShadow = '0 10px 25px rgba(0, 0, 0, 0.15)';
        
        // Animate icon
        const icon = item.querySelector('.security-icon');
        if (icon) {
            icon.style.transform = 'scale(1.3) rotate(15deg)';
        }

        // Add glow effect
        this.addSecurityGlow(item);
    }

    resetSecurityItem(item) {
        item.style.transform = 'translateX(5px) scale(1)';
        item.style.boxShadow = '0 5px 15px rgba(0, 0, 0, 0.1)';
        
        // Reset icon
        const icon = item.querySelector('.security-icon');
        if (icon) {
            icon.style.transform = 'scale(1) rotate(0deg)';
        }

        // Remove glow effect
        this.removeSecurityGlow(item);
    }

    addSecurityGlow(item) {
        const glow = document.createElement('div');
        glow.className = 'security-glow';
        glow.style.cssText = `
            position: absolute;
            top: -2px;
            left: -2px;
            right: -2px;
            bottom: -2px;
            background: linear-gradient(45deg, #3498db, #2c3e50, #3498db);
            border-radius: 12px;
            z-index: -1;
            animation: glowPulse 2s infinite;
            opacity: 0.3;
        `;
        
        item.style.position = 'relative';
        item.appendChild(glow);
    }

    removeSecurityGlow(item) {
        const glow = item.querySelector('.security-glow');
        if (glow) {
            glow.remove();
        }
    }

    handleMouseMove(e) {
        const x = e.clientX / window.innerWidth;
        const y = e.clientY / window.innerHeight;

        // Parallax effect for floating shields
        const shields = document.querySelectorAll('.mini-shield');
        shields.forEach((shield, index) => {
            const speed = (index + 1) * 8;
            shield.style.transform = `translate(${x * speed}px, ${y * speed}px) rotate(${x * 10}deg)`;
        });

        // Parallax for data waves
        const waves = document.querySelectorAll('.wave');
        waves.forEach((wave, index) => {
            const speed = (index + 1) * 3;
            wave.style.transform = `translate(calc(-50% + ${x * speed}px), calc(-50% + ${y * speed}px))`;
        });

        // Parallax for data particles
        const particles = document.querySelectorAll('.particle');
        particles.forEach((particle, index) => {
            const speed = (index + 1) * 2;
            particle.style.transform = `translate(${x * speed}px, ${y * speed}px)`;
        });
    }

    createSecurityEffects() {
        // Create floating security particles
        const container = document.querySelector('.security-bg');
        if (!container) return;

        setInterval(() => {
            this.createSecurityParticle();
        }, 2000);
    }

    createSecurityParticle() {
        const particle = document.createElement('div');
        particle.className = 'security-particle';
        
        const symbols = ['🔒', '🛡️', '🔐', '💾', '🔑'];
        particle.textContent = symbols[Math.floor(Math.random() * symbols.length)];
        
        const startX = Math.random() * window.innerWidth;
        const startY = window.innerHeight + 50;
        
        particle.style.cssText = `
            position: fixed;
            left: ${startX}px;
            top: ${startY}px;
            font-size: 1.5rem;
            opacity: 0.6;
            pointer-events: none;
            z-index: 5;
            animation: securityParticleFloat 8s linear forwards;
        `;

        document.body.appendChild(particle);

        // Remove after animation
        setTimeout(() => particle.remove(), 8000);
    }

    returnToHome() {
        this.animateButtonTransition('home');
    }

    loginAgain() {
        this.animateButtonTransition('login');
    }

    animateButtonTransition(destination) {
        // Add transition animation
        const container = document.querySelector('.logout-container');
        container.style.transition = 'all 0.5s ease';
        container.style.opacity = '0';
        container.style.transform = 'scale(0.9)';

        setTimeout(() => {
            if (destination === 'home') {
                window.location.href = '/backpage';
            } else {
                window.location.href = '/login';
            }
        }, 500);
    }

    redirectToHome() {
        window.location.href = '/backpage';
    }

    setupKeyboardNavigation() {
        document.addEventListener('keydown', (e) => {
            switch(e.key) {
                case 'Enter':
                    this.returnToHome();
                    break;
                case 'l':
                case 'L':
                    this.loginAgain();
                    break;
                case ' ':
                    this.pauseCountdown();
                    break;
                case 'Escape':
                    this.redirectToHome();
                    break;
            }
        });
    }

    // Add visual feedback for successful logout
    showSuccessAnimation() {
        const checkmark = document.querySelector('.checkmark-circle');
        if (checkmark) {
            checkmark.style.animation = 'successPulse 1s ease-out';
        }
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    const logoutPanel = new LogoutPanel();
    
    // Make functions globally available for inline onclick handlers
    window.returnToHome = () => logoutPanel.returnToHome();
    window.loginAgain = () => logoutPanel.loginAgain();
    
    // Show success animation after a short delay
    setTimeout(() => {
        logoutPanel.showSuccessAnimation();
    }, 500);
});

// Add additional animations
const additionalStyles = document.createElement('style');
additionalStyles.textContent = `
    @keyframes fadeOutScale {
        0% { opacity: 1; transform: scale(1); }
        100% { opacity: 0; transform: scale(0.8); }
    }
    
    @keyframes fadeIn {
        0% { opacity: 0; transform: translate(-50%, -50%) scale(0.9); }
        100% { opacity: 1; transform: translate(-50%, -50%) scale(1); }
    }
    
    @keyframes glowPulse {
        0%, 100% { opacity: 0.3; }
        50% { opacity: 0.6; }
    }
    
    @keyframes securityParticleFloat {
        0% {
            transform: translateY(0) rotate(0deg);
            opacity: 0;
        }
        10% {
            opacity: 0.6;
        }
        90% {
            opacity: 0.6;
        }
        100% {
            transform: translateY(-100vh) rotate(360deg);
            opacity: 0;
        }
    }
    
    @keyframes successPulse {
        0% { transform: scale(1); }
        50% { transform: scale(1.2); }
        100% { transform: scale(1); }
    }
    
    .resume-message button {
        margin-top: 0.5rem;
        padding: 0.5rem 1rem;
        background: #3498db;
        color: white;
        border: none;
        border-radius: 4px;
        cursor: pointer;
        transition: background 0.3s ease;
    }
    
    .resume-message button:hover {
        background: #2980b9;
    }
`;
document.head.appendChild(additionalStyles);
