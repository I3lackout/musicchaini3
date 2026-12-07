// KAI Assistant Toggle Functionality

document.addEventListener('DOMContentLoaded', function() {
  const kaiAssistant = document.querySelector('.kai-fixed-assistant');
  
  if (kaiAssistant) {
    // Add click event to the whole assistant when in domino mode
    kaiAssistant.addEventListener('click', function(e) {
      // If in hidden (domino) mode, show full
      if (kaiAssistant.classList.contains('kai-hidden')) {
        e.preventDefault();
        e.stopPropagation();
        showKAI();
      }
    });
    
    // Check localStorage for saved state
    const isHidden = localStorage.getItem('kai-assistant-hidden') === 'true';
    if (isHidden) {
      hideKAI(false); // Hide without saving to avoid loop
    } else {
      // Ensure assistant is visible by default
      showKAI(false);
    }
  }
});

function hideKAI(save = true) {
  const kaiAssistant = document.querySelector('.kai-fixed-assistant');
  
  if (kaiAssistant) {
    kaiAssistant.classList.add('kai-hidden');
    
    if (save) {
      localStorage.setItem('kai-assistant-hidden', 'true');
    }
  }
}

function showKAI(save = true) {
  const kaiAssistant = document.querySelector('.kai-fixed-assistant');
  
  if (kaiAssistant) {
    kaiAssistant.classList.remove('kai-hidden');
    
    if (save) {
      localStorage.setItem('kai-assistant-hidden', 'false');
    }
  }
}

// Global toggle function for inline onclick
function toggleKAI() {
  const kaiAssistant = document.querySelector('.kai-fixed-assistant');
  const isHidden = kaiAssistant.classList.contains('kai-hidden');
  
  if (isHidden) {
    showKAI();
  } else {
    hideKAI();
  }
}
