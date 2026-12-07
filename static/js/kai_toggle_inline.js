// KAI Toggle Script - moved from base.html inline
function toggleKAI() {
  console.log('toggleKAI called');
  const kaiAssistant = document.getElementById('kai-assistant');
  const kaiDomino = document.getElementById('kai-domino');
  
  if (!kaiAssistant || !kaiDomino) {
    console.warn('KAI elements not found, cannot toggle');
    return;
  }
  
  console.log('kaiAssistant:', kaiAssistant);
  console.log('kaiDomino:', kaiDomino);
  
  if (kaiAssistant.classList.contains('kai-hidden')) {
    console.log('Showing KAI');
    kaiAssistant.classList.remove('kai-hidden');
    kaiDomino.classList.remove('kai-domino-visible');
    localStorage.setItem('kai-assistant-hidden', 'false');
  } else {
    console.log('Hiding KAI');
    kaiAssistant.classList.add('kai-hidden');
    kaiDomino.classList.add('kai-domino-visible');
    localStorage.setItem('kai-assistant-hidden', 'true');
  }
}

// Load saved state and attach event listeners
document.addEventListener('DOMContentLoaded', function() {
  // Load saved state
  const kaiAssistant = document.getElementById('kai-assistant');
  const kaiDomino = document.getElementById('kai-domino');
  
  if (kaiAssistant && kaiDomino) {
    const isHidden = localStorage.getItem('kai-assistant-hidden') === 'true';
    if (isHidden) {
      kaiAssistant.classList.add('kai-hidden');
      kaiDomino.classList.add('kai-domino-visible');
    }
  } else {
    console.warn('[KAI] Elements not found during initialization');
  }
  
  // Attach event listeners with guards
  const hideBtn = document.querySelector('.kai-hide-btn');
  const domino = document.getElementById('kai-domino');
  
  if (hideBtn) {
    hideBtn.addEventListener('click', function(e) {
      e.preventDefault();
      toggleKAI();
    });
  } else {
    console.warn('[KAI] Hide button not found');
  }
  
  if (domino) {
    domino.addEventListener('click', function(e) {
      e.preventDefault();
      toggleKAI();
    });
  } else {
    console.warn('[KAI] Domino element not found');
  }
});
