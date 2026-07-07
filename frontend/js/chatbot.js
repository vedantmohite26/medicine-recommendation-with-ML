/**
 * AI Chatbot Widget
 * Dynamically injects a floating chat UI into the body and handles Gemini API interactions.
 */

(function () {
    'use strict';

    // Inject CSS
    const style = document.createElement('style');
    style.innerHTML = `
        .chatbot-widget {
            position: fixed;
            bottom: 20px;
            right: 20px;
            z-index: 1000;
            font-family: 'Inter', sans-serif;
        }
        .chatbot-toggle {
            width: 60px;
            height: 60px;
            border-radius: 50%;
            background: linear-gradient(135deg, var(--primary), var(--primary-dark));
            color: white;
            border: none;
            box-shadow: 0 4px 12px rgba(30,215,96,0.3);
            cursor: pointer;
            font-size: 24px;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: transform 0.3s ease;
        }
        .chatbot-toggle:hover {
            transform: scale(1.05);
        }
        .chatbot-panel {
            display: none;
            position: absolute;
            bottom: 80px;
            right: 0;
            width: 350px;
            height: 500px;
            background: white;
            border-radius: 16px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.15);
            flex-direction: column;
            overflow: hidden;
            border: 1px solid #e1e8ed;
        }
        .chatbot-panel.open {
            display: flex;
        }
        .chatbot-header {
            background: var(--primary);
            color: white;
            padding: 15px;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }
        .chatbot-header h4 {
            margin: 0;
            font-size: 1.1rem;
        }
        .chatbot-close {
            background: none;
            border: none;
            color: white;
            cursor: pointer;
            font-size: 1.2rem;
        }
        .chatbot-messages {
            flex: 1;
            padding: 15px;
            overflow-y: auto;
            background: #f8f9fa;
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        .chat-bubble {
            max-width: 80%;
            padding: 10px 14px;
            border-radius: 12px;
            font-size: 0.95rem;
            line-height: 1.4;
            word-wrap: break-word;
        }
        .chat-bubble.bot {
            background: white;
            color: var(--text);
            border: 1px solid #e1e8ed;
            align-self: flex-start;
            border-bottom-left-radius: 2px;
        }
        .chat-bubble.user {
            background: var(--primary);
            color: white;
            align-self: flex-end;
            border-bottom-right-radius: 2px;
        }
        .chatbot-input {
            display: flex;
            border-top: 1px solid #e1e8ed;
            padding: 10px;
            background: white;
        }
        .chatbot-input input {
            flex: 1;
            border: 1px solid #e1e8ed;
            border-radius: 20px;
            padding: 10px 15px;
            outline: none;
            font-size: 0.95rem;
        }
        .chatbot-input input:focus {
            border-color: var(--primary);
        }
        .chatbot-input button {
            background: var(--primary);
            border: none;
            color: white;
            width: 40px;
            height: 40px;
            border-radius: 50%;
            margin-left: 10px;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .typing-indicator {
            display: none;
            align-self: flex-start;
            background: white;
            padding: 10px 14px;
            border-radius: 12px;
            border: 1px solid #e1e8ed;
            font-size: 0.8rem;
            color: #888;
        }
    `;
    document.head.appendChild(style);

    // Inject HTML
    const widget = document.createElement('div');
    widget.className = 'chatbot-widget';
    widget.innerHTML = `
        <div class="chatbot-panel" id="cb-panel">
            <div class="chatbot-header">
                <h4>🤖 MedRec Assistant</h4>
                <button class="chatbot-close" id="cb-close">&times;</button>
            </div>
            <div class="chatbot-messages" id="cb-messages">
                <div class="chat-bubble bot">Hi there! I'm your MedRec AI assistant. How can I help you today?</div>
                <div class="typing-indicator" id="cb-typing">Checking knowledge base...</div>
            </div>
            <form class="chatbot-input" id="cb-form">
                <input type="text" id="cb-input" placeholder="Type a question..." autocomplete="off" required>
                <button type="submit">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon></svg>
                </button>
            </form>
        </div>
        <button class="chatbot-toggle" id="cb-toggle">💬</button>
    `;
    document.body.appendChild(widget);

    // Logic
    const $toggle = document.getElementById('cb-toggle');
    const $close = document.getElementById('cb-close');
    const $panel = document.getElementById('cb-panel');
    const $form = document.getElementById('cb-form');
    const $input = document.getElementById('cb-input');
    const $messages = document.getElementById('cb-messages');
    const $typing = document.getElementById('cb-typing');
    
    let chatHistory = [];

    function toggleChat() {
        $panel.classList.toggle('open');
        if ($panel.classList.contains('open')) {
            $input.focus();
        }
    }

    $toggle.addEventListener('click', toggleChat);
    $close.addEventListener('click', toggleChat);

    function addMessage(text, sender) {
        const div = document.createElement('div');
        div.className = `chat-bubble ${sender}`;
        div.textContent = text;
        $messages.insertBefore(div, $typing);
        $messages.scrollTop = $messages.scrollHeight;
    }

    $form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const msg = $input.value.trim();
        if (!msg) return;

        addMessage(msg, 'user');
        chatHistory.push({ role: 'user', content: msg });
        
        $input.value = '';
        
        $typing.style.display = 'block';
        $messages.scrollTop = $messages.scrollHeight;

        try {
            const res = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: msg, history: chatHistory })
            });
            const data = await res.json();
            $typing.style.display = 'none';

            if (data.error) {
                addMessage("Oops! Encountered an error: " + data.error, 'bot');
            } else {
                addMessage(data.response, 'bot');
                chatHistory.push({ role: 'assistant', content: data.response });
            }
        } catch (err) {
            $typing.style.display = 'none';
            addMessage("Network error: Could not reach the server.", 'bot');
        }
    });

})();
