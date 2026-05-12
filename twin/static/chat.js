// Chat System
let chatMessages = [];
let isStreaming = false;

const chatPanel = document.getElementById('chat-panel');
const chatInput = document.getElementById('chat-input');
const chatSendBtn = document.getElementById('chat-send');
const chatCloseBtn = document.getElementById('chat-close');
const chatTextarea = document.getElementById('chat-textarea');
const chatSubmitBtn = document.getElementById('chat-submit');
const messagesContainer = document.getElementById('chat-messages');
const contextConcepts = document.getElementById('context-concepts');
const contextNotes = document.getElementById('context-notes');
const contextRecent = document.getElementById('context-recent');

// Open chat from presence bar
chatInput.addEventListener('focus', () => {
    showChat();
    chatTextarea.focus();
});

chatSendBtn.addEventListener('click', () => {
    const text = chatInput.value.trim();
    if (text) {
        showChat();
        sendMessage(text);
        chatInput.value = '';
    }
});

chatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
        chatSendBtn.click();
    }
});

// Close chat
chatCloseBtn.addEventListener('click', () => {
    chatPanel.classList.add('hidden');
    document.getElementById('presence-panel').classList.remove('hidden');
});

// Send from chat panel
chatSubmitBtn.addEventListener('click', () => {
    const text = chatTextarea.value.trim();
    if (text && !isStreaming) {
        sendMessage(text);
        chatTextarea.value = '';
    }
});

chatTextarea.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        chatSubmitBtn.click();
    }
});

async function sendMessage(text) {
    // Add user message
    addMessage('user', text);
    isStreaming = true;

    // Add assistant placeholder
    const assistantDiv = addMessage('assistant', '');

    // Fetch context first
    await loadContext(text);

    // Stream response
    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({message: text}),
        });

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullText = '';

        while (true) {
            const {done, value} = await reader.read();
            if (done) break;
            const chunk = decoder.decode(value, {stream: true});
            fullText += chunk;
            assistantDiv.textContent = fullText;
            messagesContainer.scrollTop = messagesContainer.scrollHeight;
        }

    } catch (err) {
        assistantDiv.textContent = 'Error: Could not reach twin.';
        console.error(err);
    }

    isStreaming = false;
}

function addMessage(role, text) {
    const div = document.createElement('div');
    div.className = `message ${role}`;
    div.textContent = text;
    messagesContainer.appendChild(div);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
    return div;
}

async function loadContext(query) {
    // Load concepts
    const concepts = await fetch('/api/concepts?limit=8').then(r => r.json());
    contextConcepts.innerHTML = '<h4>Concepts</h4>';
    (concepts.concepts || []).forEach(c => {
        const item = document.createElement('div');
        item.className = 'context-item';
        item.textContent = c.label;
        contextConcepts.appendChild(item);
    });

    // Search vault
    const vaultResults = await fetch('/api/obsidian/search', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({query}),
    }).then(r => r.json());

    contextNotes.innerHTML = '<h4>Relevant Notes</h4>';
    (vaultResults.results || []).slice(0, 5).forEach(r => {
        const item = document.createElement('div');
        item.className = 'context-item';
        item.innerHTML = `<strong>${r.title}</strong><br>${r.snippet}`;
        contextNotes.appendChild(item);
    });

    // Recent events
    const recent = await fetch('/api/events/recent?n=5').then(r => r.json());
    contextRecent.innerHTML = '<h4>Recent Activity</h4>';
    (recent.events || []).forEach(e => {
        const item = document.createElement('div');
        item.className = 'context-item';
        item.textContent = `[${e.source}] ${e.content.slice(0, 60)}`;
        contextRecent.appendChild(item);
    });
}

function showChat() {
    document.getElementById('setup-panel').classList.add('hidden');
    document.getElementById('presence-panel').classList.add('hidden');
    chatPanel.classList.remove('hidden');
}
