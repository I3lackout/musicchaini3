// KAI District JavaScript - Knowledgeable AI Guide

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

// Helper function to get CSRF token from cookies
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

const KAI_AVATAR_HTML = '<div class="kai-avatar-small"><img src="/static/img/KIQAI3.png" alt="KAI" width="30" height="30"></div>';

function kaiSend(message) {
  console.log('KAI: Suggestion button clicked:', message);
  document.getElementById('kai-input').value = message;
  kaiSendMessage();
}

function kaiSendMessage() {
  const input = document.getElementById('kai-input');
  const message = input.value.trim();
  
  console.log('KAI: Sending message:', message);
  
  if (!message) return;
  
  // Add user message
  const messagesContainer = document.getElementById('kai-messages');
  const userMessageDiv = document.createElement('div');
  userMessageDiv.className = 'kai-message kai-user-message';
  userMessageDiv.innerHTML = `
    <div class="kai-avatar-small">👤</div>
    <div class="kai-bubble">${message}</div>
  `;
  messagesContainer.appendChild(userMessageDiv);
  
  // Clear input
  input.value = '';
  
  // Show typing indicator
  const typingDiv = document.createElement('div');
  typingDiv.className = 'kai-message kai-typing';
  typingDiv.innerHTML = `
    ${KAI_AVATAR_HTML}
    <div class="kai-bubble">🤔 Thinking...</div>
  `;
  messagesContainer.appendChild(typingDiv);
  
  // Scroll to bottom
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
  
  // Send to backend
  fetch('/ki-musicchain-district/kai-chat', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': document.getElementById('csrf-token').value || getCookie('csrf_token')
    },
    body: JSON.stringify({ message: message })
  })
  .then(response => {
    console.log('KAI: Response status:', response.status);
    return response.json();
  })
  .then(data => {
    console.log('KAI: Response data:', data);
    // Remove typing indicator
    typingDiv.remove();
    
    // Add KAI response
    const kaiResponseDiv = document.createElement('div');
    kaiResponseDiv.className = 'kai-message';
    const content = data.response || data.error || 'Sorry, something went wrong.';
    kaiResponseDiv.innerHTML = `
      ${KAI_AVATAR_HTML}
      <div class="kai-bubble">${formatKaiMarkdown(content)}</div>
    `;
    messagesContainer.appendChild(kaiResponseDiv);
    
    // Scroll to bottom
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  })
  .catch(error => {
    console.error('KAI: Error:', error);
    typingDiv.remove();
    const errorDiv = document.createElement('div');
    errorDiv.className = 'kai-message';
    errorDiv.innerHTML = `
      ${KAI_AVATAR_HTML}
      <div class="kai-bubble">Sorry, I'm having trouble responding right now. Please try again!</div>
    `;
    messagesContainer.appendChild(errorDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  });
}

// Initialize event listeners
document.addEventListener('DOMContentLoaded', function() {
  // Suggestion buttons
  const suggestionButtons = document.querySelectorAll('.kai-suggestion');
  suggestionButtons.forEach(button => {
    button.addEventListener('click', function() {
      const message = this.getAttribute('data-message');
      kaiSend(message);
    });
  });
  
  // Send button
  const sendButton = document.getElementById('kai-send');
  if (sendButton) {
    sendButton.addEventListener('click', kaiSendMessage);
  }
  
  // Enter key to send
  const input = document.getElementById('kai-input');
  if (input) {
    input.addEventListener('keypress', function(e) {
      if (e.key === 'Enter') {
        kaiSendMessage();
      }
    });
  }
});
