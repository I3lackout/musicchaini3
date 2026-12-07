// Settings Page JavaScript

// Delete Account Modal Functions
function showDeleteAccountConfirmation() {
    document.getElementById('delete-account-modal').style.display = 'block';
    document.getElementById('confirmation-text').value = '';
    document.getElementById('confirm-delete-btn').disabled = true;
}

function closeDeleteAccountModal() {
    document.getElementById('delete-account-modal').style.display = 'none';
}

// Enable delete button only when correct confirmation text is entered
document.addEventListener('DOMContentLoaded', function() {
    const confirmationText = document.getElementById('confirmation-text');
    const confirmBtn = document.getElementById('confirm-delete-btn');
    
    if (confirmationText && confirmBtn) {
        confirmationText.addEventListener('input', function(e) {
            if (e.target.value === 'DELETE MY ACCOUNT') {
                confirmBtn.disabled = false;
            } else {
                confirmBtn.disabled = true;
            }
        });
    }
    
    // Close modal when clicking outside
    window.onclick = function(event) {
        const modal = document.getElementById('delete-account-modal');
        if (event.target === modal) {
            closeDeleteAccountModal();
        }
    }
    
    // Close modal with Escape key
    document.addEventListener('keydown', function(event) {
        if (event.key === 'Escape') {
            closeDeleteAccountModal();
        }
    });
});

// Settings page enhancements
document.addEventListener('DOMContentLoaded', function() {
    const settingsLinks = document.querySelectorAll('.mc-settings-link');
    settingsLinks.forEach((link) => {
        if (!window.McMobileShell || typeof window.McMobileShell.withShellQuery !== 'function') {
            return;
        }
        const href = link.getAttribute('href');
        if (href && href.startsWith('/')) {
            link.setAttribute('href', window.McMobileShell.withShellQuery(href));
        }
    });

    const settingsList = document.querySelector('.settings');
    if (settingsList) {
        settingsList.style.scrollBehavior = 'smooth';
    }
    
    // Add hover effects to settings items
    const settingsItems = document.querySelectorAll('.settings li');
    settingsItems.forEach(item => {
        item.addEventListener('mouseenter', function() {
            this.style.backgroundColor = '#2a2a2a';
            this.style.paddingLeft = '10px';
            this.style.transition = 'all 0.3s ease';
        });
        
        item.addEventListener('mouseleave', function() {
            this.style.backgroundColor = 'transparent';
            this.style.paddingLeft = '0';
        });
    });
});
