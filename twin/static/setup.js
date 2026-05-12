// Setup Wizard State
let setupState = {
    step: 1,
    vaultPath: '',
    llmProvider: 'ollama',
    llmModel: 'llama3',
    apiKey: '',
    screenObs: false,
};

// DOM Elements
const setupPanel = document.getElementById('setup-panel');
const presencePanel = document.getElementById('presence-panel');
const chatPanel = document.getElementById('chat-panel');
const progressPanel = document.getElementById('bootstrap-progress');

async function init() {
    const status = await fetch('/api/status').then(r => r.json());

    if (!status.setup_complete) {
        showSetup();
        checkOllama();
    } else {
        showPresence();
        loadIdentity();
    }
}

function showSetup() {
    setupPanel.classList.remove('hidden');
    presencePanel.classList.add('hidden');
    chatPanel.classList.add('hidden');
}

function showPresence() {
    setupPanel.classList.add('hidden');
    presencePanel.classList.remove('hidden');
    chatPanel.classList.add('hidden');
}

function showChat() {
    setupPanel.classList.add('hidden');
    presencePanel.classList.add('hidden');
    chatPanel.classList.remove('hidden');
    document.getElementById('chat-textarea').focus();
}

// Step Navigation
function setStep(n) {
    setupState.step = n;
    document.querySelectorAll('.step-content').forEach(el => el.classList.remove('active'));
    document.querySelector(`.step-content[data-step="${n}"]`).classList.add('active');
    document.querySelectorAll('.step-dot').forEach((el, i) => {
        el.classList.toggle('active', i + 1 <= n);
    });
}

// Step 1: Vault
const vaultInput = document.getElementById('vault-path');
const pickVaultBtn = document.getElementById('pick-vault-btn');
const step1Next = document.getElementById('step1-next');

pickVaultBtn.addEventListener('click', async () => {
    if ('showDirectoryPicker' in window) {
        try {
            const dirHandle = await window.showDirectoryPicker();
            vaultInput.value = dirHandle.name;
            setupState.vaultPath = dirHandle.name; // We use the name; backend resolves path
        } catch (e) {
            console.log('Directory picker cancelled');
        }
    } else {
        vaultInput.focus();
    }
});

step1Next.addEventListener('click', () => {
    setupState.vaultPath = vaultInput.value;
    setStep(2);
});

// Step 2: LLM
const llmOptions = document.querySelectorAll('.llm-option');
const ollamaModel = document.getElementById('ollama-model');
const openaiKey = document.getElementById('openai-key');
const anthropicKey = document.getElementById('anthropic-key');
const step2Next = document.getElementById('step2-next');

llmOptions.forEach(opt => {
    opt.addEventListener('click', () => {
        llmOptions.forEach(o => o.classList.remove('selected'));
        opt.classList.add('selected');
        setupState.llmProvider = opt.dataset.provider;
    });
});

ollamaModel.addEventListener('change', (e) => {
    setupState.llmModel = e.target.value;
});

async function checkOllama() {
    const status = await fetch('/api/status').then(r => r.json());
    const badge = document.getElementById('ollama-status');
    if (status.ollama_available) {
        badge.textContent = 'Detected';
        badge.classList.add('online');
    } else {
        badge.textContent = 'Not detected';
    }
}

step2Next.addEventListener('click', () => {
    if (setupState.llmProvider === 'openai') {
        setupState.apiKey = openaiKey.value;
        setupState.llmModel = 'gpt-4';
    } else if (setupState.llmProvider === 'anthropic') {
        setupState.apiKey = anthropicKey.value;
        setupState.llmModel = 'claude-3-opus-20240229';
    }
    setStep(3);
});

// Step 3: Screen Observation
const screenToggle = document.getElementById('screen-obs-toggle');
const finishSetup = document.getElementById('finish-setup');

screenToggle.addEventListener('change', (e) => {
    setupState.screenObs = e.target.checked;
});

finishSetup.addEventListener('click', async () => {
    // Show progress
    document.querySelector('.wizard-steps').classList.add('hidden');
    progressPanel.classList.remove('hidden');

    // Submit setup
    const payload = {
        vault_path: setupState.vaultPath,
        llm: {
            provider: setupState.llmProvider,
            model: setupState.llmModel,
            api_key: setupState.apiKey || null,
            base_url: setupState.llmProvider === 'ollama' ? 'http://localhost:11434' : null,
        },
        screen_observation: setupState.screenObs,
    };

    await fetch('/api/setup', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(payload),
    });

    // Connect WebSocket for progress
    connectWebSocket();
    // Also poll SSE
    pollProgress();
});

function connectWebSocket() {
    const ws = new WebSocket(`ws://${window.location.host}/ws`);
    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        if (data.type === 'bootstrap') {
            updateProgress(data.data);
        }
    };
}

async function pollProgress() {
    const response = await fetch('/api/setup/progress');
    const reader = response.body.getReader();
    const decoder = new TextDecoder();

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value);
        const lines = chunk.split('\n');
        for (const line of lines) {
            if (line.startsWith('data: ')) {
                try {
                    const data = JSON.parse(line.slice(6));
                    updateProgress(data);
                    if (data.percent === 100) {
                        setTimeout(() => {
                            showPresence();
                            loadIdentity();
                        }, 500);
                        return;
                    }
                } catch (e) {}
            }
        }
    }
}

function updateProgress(data) {
    const fill = document.getElementById('progress-fill');
    const label = document.getElementById('progress-label');
    fill.style.width = `${data.percent}%`;
    label.textContent = data.step;
}

// Initialize
init();
