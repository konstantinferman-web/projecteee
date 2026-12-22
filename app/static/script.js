const STORAGE_KEY = 'gym_chat_history';

const messagesDiv = document.getElementById('messages');
const form = document.getElementById('chatForm');
const input = document.getElementById('userInput');
const sendBtn = document.getElementById('sendBtn');
const clearBtn = document.getElementById('clearBtn');
const errorText = document.getElementById('errorText');

let isBotTyping = false;

function loadHistory() {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) {
        const items = JSON.parse(saved);
        messagesDiv.innerHTML = '';
        items.forEach(item => addMessage(item.text, item.who, false));
    }
}

function saveHistory() {
    const items = [];
    messagesDiv.querySelectorAll('.msg').forEach(el => {
        const who = el.classList.contains('user') ? 'user' : 'bot';
        items.push({ who, text: el.textContent });
    });
    localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
}

function addMessage(text, who, scroll = true) {
    const div = document.createElement('div');
    div.className = 'msg ' + who;
    div.textContent = text;
    messagesDiv.appendChild(div);
    if (scroll) {
        messagesDiv.scrollTop = messagesDiv.scrollHeight;
    }
}

function setTypingState(state) {
    isBotTyping = state;
    input.disabled = state;
    sendBtn.disabled = state;
}

function delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

async function sendMessage(text) {
    addMessage(text, 'user');
    saveHistory();

    setTypingState(true);
    const typingEl = document.createElement('div');
    typingEl.className = 'msg bot';
    typingEl.textContent = 'Бот печатает...';
    messagesDiv.appendChild(typingEl);
    messagesDiv.scrollTop = messagesDiv.scrollHeight;

    try {
        await delay(1200);
        const res = await fetch('/chat/simple', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text })
        });
        if (!res.ok) throw new Error('Ошибка сервера');
        const data = await res.json();
        typingEl.textContent = data.reply;
    } catch (e) {
        typingEl.textContent = 'Ошибка соединения с сервером.';
    } finally {
        setTypingState(false);
        input.focus();
        saveHistory();
    }
}

form.addEventListener('submit', async (e) => {
    e.preventDefault();
    errorText.textContent = '';
    const text = input.value.trim();

    if (!text) {
        errorText.textContent = 'Введите сообщение.';
        return;
    }
    if (text.length > 2000) {
        errorText.textContent = 'Сообщение слишком длинное.';
        return;
    }
    if (isBotTyping) return;

    input.value = '';
    await sendMessage(text);
});

clearBtn.addEventListener('click', () => {
    messagesDiv.innerHTML = '<div class="msg bot">Привет! Я фитнес-бот. Спроси про тренировку, упражнения, абонемент или тренера.</div>';
    localStorage.removeItem(STORAGE_KEY);
    errorText.textContent = '';
    input.focus();
});

loadHistory();