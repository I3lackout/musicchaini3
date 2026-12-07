// KAI District Ring JavaScript - Ring-specific chat functionality

// Markdown formatting helper
function formatKaiMarkdown(text) {
  if (!text) return '';
  let html = String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

  // Links: [Text](url)
  html = html.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" class="kai-link" target="_blank">$1</a>');

  // Bold: **Text**
  html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

  // Italic: *Text*
  html = html.replace(/\*([^*]+)\*/g, '<em>$1</em>');

  // Bullet list lines starting with "- "
  const lines = html.split('\n');
  const out = [];
  let inList = false;

  for (let i = 0; i < lines.length; i++) {
    const trimmed = lines[i].trim();
    if (trimmed.startsWith('- ')) {
      if (!inList) {
        out.push('<ul class="kai-bullet-list">');
        inList = true;
      }
      out.push(`<li>${trimmed.substring(2)}</li>`);
    } else {
      if (inList) {
        out.push('</ul>');
        inList = false;
      }
      out.push(lines[i]);
    }
  }
  if (inList) {
    out.push('</ul>');
  }

  html = out.join('\n');
  // Convert newlines to <br> outside <ul> and <li> tags
  html = html.replace(/\n(?!(?:<ul|<li|<\/ul|<\/li))/g, '<br>');
  return html;
}

// Helper function to get CSRF token
function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      if (cookie.substring(0, name.length + 1) === (name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
        break;
      }
    }
  }
  return cookieValue;
}

const KAI_AVATAR_HTML = '<div class="kai-avatar"><img src="/static/img/KIQAI3.png" alt="KAI" width="30" height="30"></div>';

// Outer Ring chat functions
function sendOuterMessage(customMessage) {
  const input = document.getElementById('kai-outer-input');
  const message = customMessage || input.value.trim();
  
  if (!message) return;
  
  // Add user message
  const messagesContainer = document.getElementById('kai-outer-messages');
  const userMessageDiv = document.createElement('div');
  userMessageDiv.className = 'kai-message kai-user-message';
  userMessageDiv.innerHTML = `
    <div class="kai-avatar">👤</div>
    <div class="kai-bubble">${message}</div>
  `;
  messagesContainer.appendChild(userMessageDiv);
  
  // Clear input if not custom message
  if (!customMessage) {
    input.value = '';
  }
  
  // Show typing indicator
  const typingDiv = document.createElement('div');
  typingDiv.className = 'kai-message kai-ai-message';
  typingDiv.innerHTML = `
    ${KAI_AVATAR_HTML}
    <div class="kai-message-content">🤔 Thinking...</div>
  `;
  messagesContainer.appendChild(typingDiv);
  
  // Scroll to bottom
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
  
  // Send to backend
  fetch('/ki-musicchain-district/kai-chat', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || getCookie('csrf_token')
    },
    body: JSON.stringify({ message: message })
  })
  .then(response => response.json())
  .then(data => {
    typingDiv.remove();
    
    const kaiResponseDiv = document.createElement('div');
    kaiResponseDiv.className = 'kai-message kai-ai-message';
    const content = data.response || data.error || 'Sorry, something went wrong.';
    kaiResponseDiv.innerHTML = `
      ${KAI_AVATAR_HTML}
      <div class="kai-bubble">${formatKaiMarkdown(content)}</div>
    `;
    messagesContainer.appendChild(kaiResponseDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  })
  .catch(error => {
    console.error('Error:', error);
    typingDiv.remove();
    const errorDiv = document.createElement('div');
    errorDiv.className = 'kai-message kai-ai-message';
    errorDiv.innerHTML = `
      ${KAI_AVATAR_HTML}
      <div class="kai-message-content">Sorry, I'm having trouble responding right now. Please try again!</div>
    `;
    messagesContainer.appendChild(errorDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  });
}

function handleOuterKeyPress(event) {
  if (event.key === 'Enter') {
    sendOuterMessage();
  }
}

// Member Ring chat functions
function sendMemberMessage(customMessage) {
  const input = document.getElementById('kai-member-input');
  const message = customMessage || input.value.trim();
  
  if (!message) return;
  
  // Add user message
  const messagesContainer = document.getElementById('kai-member-messages');
  const userMessageDiv = document.createElement('div');
  userMessageDiv.className = 'kai-message kai-user-message';
  userMessageDiv.innerHTML = `
    <div class="kai-avatar">👤</div>
    <div class="kai-bubble">${message}</div>
  `;
  messagesContainer.appendChild(userMessageDiv);
  
  // Clear input if not custom message
  if (!customMessage) {
    input.value = '';
  }
  
  // Show typing indicator
  const typingDiv = document.createElement('div');
  typingDiv.className = 'kai-message kai-ai-message';
  typingDiv.innerHTML = `
    ${KAI_AVATAR_HTML}
    <div class="kai-message-content">🤔 Thinking...</div>
  `;
  messagesContainer.appendChild(typingDiv);
  
  // Scroll to bottom
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
  
  // Send to backend
  fetch('/ki-musicchain-district/member-chat', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || getCookie('csrf_token')
    },
    body: JSON.stringify({ message: message })
  })
  .then(response => response.json())
  .then(data => {
    typingDiv.remove();
    
    const kaiResponseDiv = document.createElement('div');
    kaiResponseDiv.className = 'kai-message kai-ai-message';
    const content = data.response || data.error || 'Sorry, something went wrong.';
    kaiResponseDiv.innerHTML = `
      ${KAI_AVATAR_HTML}
      <div class="kai-bubble">${formatKaiMarkdown(content)}</div>
    `;
    messagesContainer.appendChild(kaiResponseDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  })
  .catch(error => {
    console.error('Error:', error);
    typingDiv.remove();
    const errorDiv = document.createElement('div');
    errorDiv.className = 'kai-message kai-ai-message';
    errorDiv.innerHTML = `
      ${KAI_AVATAR_HTML}
      <div class="kai-message-content">Sorry, I'm having trouble responding right now. Please try again!</div>
    `;
    messagesContainer.appendChild(errorDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  });
}

function handleMemberKeyPress(event) {
  if (event.key === 'Enter') {
    sendMemberMessage();
  }
}

// Initialize event listeners when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
  // Outer Ring suggestion buttons
  const outerSuggestions = document.querySelectorAll('#kai-outer-messages ~ .kai-input-area .kai-suggestion');
  outerSuggestions.forEach(button => {
    button.addEventListener('click', function() {
      const message = this.getAttribute('data-message');
      sendOuterMessage(message);
    });
  });
  
  // Outer Ring send button
  const outerSendButton = document.getElementById('kai-outer-send');
  if (outerSendButton) {
    outerSendButton.addEventListener('click', function() {
      sendOuterMessage();
    });
  }
  
  // Outer Ring input enter key
  const outerInput = document.getElementById('kai-outer-input');
  if (outerInput) {
    outerInput.addEventListener('keypress', function(e) {
      if (e.key === 'Enter') {
        sendOuterMessage();
      }
    });
  }
  
  // Member Ring suggestion buttons
  const memberSuggestions = document.querySelectorAll('#kai-member-messages ~ .kai-input-area .kai-suggestion');
  memberSuggestions.forEach(button => {
    button.addEventListener('click', function() {
      const message = this.getAttribute('data-message');
      sendMemberMessage(message);
    });
  });
  
  // Member Ring send button
  const memberSendButton = document.getElementById('kai-member-send');
  if (memberSendButton) {
    memberSendButton.addEventListener('click', function() {
      sendMemberMessage();
    });
  }
  
  // Member Ring input enter key
  const memberInput = document.getElementById('kai-member-input');
  if (memberInput) {
    memberInput.addEventListener('keypress', function(e) {
      if (e.key === 'Enter') {
        sendMemberMessage();
      }
    });
  }
});
