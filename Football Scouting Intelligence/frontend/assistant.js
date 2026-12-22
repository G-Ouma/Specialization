// Scout assistant: a floating chat. Until the scout opens it, the app works exactly as before.
// Once they talk to it, it searches, reads reports and drives the page for them.
// Relies on el()/leagueFilter() (script.js), the shortlist helpers (shortlist.js),
// homeState/newHomeSearch/setPressed (home.js) and clearPitchChoice (pitch.js).

const CHAT_KEY = "scout-chat";
const CHAT_SUGGESTIONS = [
    "Find me a striker who wins headers, not from the Premier League",
    "Who are the best goalkeepers at keeping goals out?",
    "Which players play like Mesut Özil?",
];

const chatFab = document.getElementById("chat-open");
const chatPanel = document.getElementById("chat-panel");
const chatLog = document.getElementById("chat-log");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const chatSend = document.getElementById("chat-send");
const chatSizeButton = document.getElementById("chat-size");
let chatBusy = false;

function chatHistory() {
    try {
        const saved = JSON.parse(sessionStorage.getItem(CHAT_KEY) || "[]");
        return Array.isArray(saved) ? saved.filter(item => item && typeof item.content === "string") : [];
    } catch (error) {
        return [];
    }
}

function saveChatHistory(history) {
    sessionStorage.setItem(CHAT_KEY, JSON.stringify(history.slice(-30)));
}

const chatPhone = () => matchMedia("(max-width: 600px)").matches;

// A player's name as a link to their report. The chat stays open beside it (on a phone it shrinks).
function chatPlayerLink(name) {
    const link = el("a", "chat-player-link", name);
    link.href = `#report/${encodeURIComponent(name)}`;
    link.addEventListener("click", () => { if (chatPhone()) peekChat(); });
    return link;
}

function chatLinkPlayers(text, players) {
    if (!players.length) return [document.createTextNode(text)];
    const escaped = [...players].sort((a, b) => b.length - a.length).map(name => name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    const parts = text.split(new RegExp(`(${escaped.join("|")})`, "g"));
    return parts.filter(Boolean).map(part => players.includes(part) ? chatPlayerLink(part) : document.createTextNode(part));
}

// Text with **bold** and player names, built as nodes, never as HTML
function chatText(text, players = []) {
    const parts = String(text).split(/\*\*(.+?)\*\*/g);
    return parts.flatMap((part, index) => {
        const nodes = chatLinkPlayers(part, players);
        if (!(index % 2)) return nodes;
        const strong = el("strong");
        strong.append(...nodes);
        return [strong];
    });
}

function chatBubble(role, text, extra = "", players = []) {
    const bubble = el("div", `chat-bubble ${role === "user" ? "from-scout" : "from-assistant"} ${extra}`.trim());
    bubble.append(...chatText(text, players));
    return bubble;
}

function chatSuggestionButtons(suggestions) {
    const box = el("div", "chat-suggestions");
    suggestions.forEach(text => {
        const button = el("button", null, text);
        button.type = "button";
        button.addEventListener("click", () => sendChat(text));
        box.append(button);
    });
    return box;
}

function renderChat() {
    const history = chatHistory();
    const items = [chatBubble("assistant", "Hi! Tell me what kind of player you need, and I'll search, explain and open the pages for you.")];
    if (!history.length) items.push(chatSuggestionButtons(CHAT_SUGGESTIONS));
    history.forEach((item, index) => {
        items.push(chatBubble(item.role, item.content, "", item.players || []));
        if (item.done) items.push(el("p", "chat-done", item.done));
        // Next steps are offered under the latest answer only
        const latest = index === history.length - 1;
        if (latest && item.role === "assistant" && item.suggestions?.length) items.push(chatSuggestionButtons(item.suggestions));
    });
    chatLog.replaceChildren(...items);
    chatLog.scrollTop = chatLog.scrollHeight;
}

function openChat() {
    chatPanel.hidden = false;
    document.body.classList.add("chat-open");
    chatFab.setAttribute("aria-expanded", "true");
    renderChat();
    chatInput.focus();
}

// ---------- Size on a phone: full screen, or a sheet the scout drags to any height ----------
const CHAT_HEIGHT_KEY = "scout-chat-height";
const CHAT_MIN_HEIGHT = 0.25;  // of the screen
const CHAT_FULL_AT = 0.92;     // dragged above this, it becomes full screen

function chatSheetHeight() {
    const saved = Number(sessionStorage.getItem(CHAT_HEIGHT_KEY));
    return saved >= CHAT_MIN_HEIGHT && saved < CHAT_FULL_AT ? saved : 0.5;
}

function setChatHeight(fraction) {
    document.documentElement.style.setProperty("--chat-height", `${Math.round(fraction * 100)}dvh`);
}

function setSizeLabel(label) {
    chatSizeButton.setAttribute("aria-label", label);
    chatSizeButton.title = label;
}

// The page shows above the chat, so the scout sees what changed
function peekChat(fraction = chatSheetHeight()) {
    setChatHeight(fraction);
    chatPanel.classList.add("is-peek");
    document.body.classList.add("chat-peek");
    setSizeLabel("Full screen");
    chatLog.scrollTop = chatLog.scrollHeight;
}

function expandChat() {
    chatPanel.classList.remove("is-peek");
    document.body.classList.remove("chat-peek");
    setSizeLabel("Half screen");
    chatLog.scrollTop = chatLog.scrollHeight;
}

// Drag the handle or the title bar to resize
function startChatDrag(event) {
    if (!chatPhone() || event.target.closest("button")) return;
    event.preventDefault();
    let fraction = chatSheetHeight();
    const move = moveEvent => {
        fraction = Math.min(1, Math.max(CHAT_MIN_HEIGHT, (innerHeight - moveEvent.clientY) / innerHeight));
        peekChat(fraction);
    };
    const end = () => {
        removeEventListener("pointermove", move);
        removeEventListener("pointerup", end);
        removeEventListener("pointercancel", end);
        if (fraction >= CHAT_FULL_AT) return expandChat();
        sessionStorage.setItem(CHAT_HEIGHT_KEY, String(fraction));
        peekChat(fraction);
    };
    addEventListener("pointermove", move);
    addEventListener("pointerup", end);
    addEventListener("pointercancel", end);
}

// Minimise keeps the conversation; the floating button brings it back
function closeChat() {
    expandChat();
    chatPanel.hidden = true;
    document.body.classList.remove("chat-open");
    chatFab.setAttribute("aria-expanded", "false");
    chatFab.textContent = chatHistory().length ? "Back to the assistant" : "Ask the assistant";
}

function currentPage() {
    const anchor = location.hash.replace("#", "");
    if (anchor.startsWith("report/")) return `report (${decodeURIComponent(anchor.slice(7))})`;
    if (anchor.startsWith("compare")) return "compare";
    if (anchor === "shortlist") return "shortlist";
    if (anchor === "advanced") return "scout table";
    return "find";
}

// ---------- What the assistant asks the page to do ----------
function chatSelectLeague(select, competition) {
    const option = [...select.options].find(item => item.value && leagueFilter(item.value).competition === competition);
    select.value = option ? option.value : "";
}

function chatShowSearch(action) {
    if (currentPage() !== "find") location.hash = "#home";
    chatSelectLeague(document.getElementById("home-league"), action.competition);
    chatSelectLeague(document.getElementById("home-exclude"), action.exclude_competition);
    document.getElementById("home-minutes").value = String(action.minimum_minutes);
    document.getElementById("home-nationality").value = action.nationality || "";
    document.getElementById("home-gems").checked = Boolean(action.hidden_gems);

    document.querySelectorAll(".mode-button").forEach(button => button.setAttribute("aria-pressed", String(button.dataset.mode === "needs")));
    document.getElementById("need-panel").hidden = false;
    document.getElementById("pitch-panel").hidden = true;
    clearPitchChoice();
    setPressed(".need-card", document.querySelector(`.need-card[data-role="${action.role}"]`));
    Object.assign(homeState, {role: action.role, position: action.position, label: null});
    newHomeSearch();
    // Bring the results into view, above the chat on a phone
    setTimeout(() => document.getElementById("home-results-title").scrollIntoView({behavior: "smooth", block: "start"}), 50);
    return "Showing the results on Find a player.";
}

function chatOpenPage(action) {
    if (action.page === "report") location.hash = `#report/${encodeURIComponent(action.player)}`;
    else if (action.page === "compare") location.hash = `#compare/${encodeURIComponent(action.player)}/${encodeURIComponent(action.other_player)}`;
    else if (action.page === "shortlist") location.hash = "#shortlist";
    else location.hash = "#home";
    return action.page === "report" ? `Opened ${action.player}'s report.`
        : action.page === "compare" ? `Opened ${action.player} vs ${action.other_player}.`
        : `Opened the ${action.page === "find" ? "Find a player" : "shortlist"} page.`;
}

function chatAddToShortlist(action) {
    if (!isShortlisted(action.name)) {
        saveShortlist([...getShortlist(), {name: action.name, team: action.team, competition: action.competition, need: needKey(action.need), note: ""}]);
    }
    if (currentPage() === "shortlist") renderShortlist();
    return `Added ${action.name} to your shortlist.`;
}

function runChatActions(actions) {
    const done = actions.map(action =>
        action.type === "show_search" ? chatShowSearch(action)
        : action.type === "open_page" ? chatOpenPage(action)
        : action.type === "add_to_shortlist" ? chatAddToShortlist(action)
        : null
    ).filter(Boolean);
    return done.join(" ");
}

// ---------- Talking ----------
async function sendChat(text) {
    const message = text.trim();
    if (!message || chatBusy) return;
    chatBusy = true;
    chatSend.disabled = true;
    chatInput.value = "";
    growChatInput();

    const history = [...chatHistory(), {role: "user", content: message}];
    saveChatHistory(history);
    renderChat();
    const waiting = chatBubble("assistant", "Looking into it...", "is-waiting");
    chatLog.append(waiting);
    chatLog.scrollTop = chatLog.scrollHeight;

    try {
        const response = await fetch(`${API_URL}/ai/chat`, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                messages: history.map(({role, content}) => ({role, content})),
                page: currentPage(),
                shortlist: getShortlist().map(item => ({name: item.name, need: item.need || null})),
            }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Sorry, something went wrong. The rest of the app still works.");

        const done = runChatActions(data.actions || []);
        saveChatHistory([...history, {
            role: "assistant", content: data.reply, done,
            players: data.players || [], suggestions: data.suggestions || [],
        }]);
        renderChat();

        // On a phone the chat covers the page: after the first question, or when the page changes,
        // it becomes a half-screen sheet (or the height the scout dragged it to)
        const first = !history.slice(0, -1).some(item => item.role === "assistant");
        const changed = (data.actions || []).some(action => action.type !== "add_to_shortlist");
        if (chatPhone() && (first || changed) && !chatPanel.classList.contains("is-peek")) peekChat();
    } catch (error) {
        waiting.replaceWith(chatBubble("assistant", error.message, "is-error"));
    } finally {
        chatBusy = false;
        chatSend.disabled = false;
    }
}

chatFab.addEventListener("click", openChat);
document.getElementById("chat-minimise").addEventListener("click", closeChat);
// End chat: forget the conversation and close
document.getElementById("chat-close").addEventListener("click", () => {
    sessionStorage.removeItem(CHAT_KEY);
    closeChat();
});
chatSizeButton.addEventListener("click", () => chatPanel.classList.contains("is-peek") ? expandChat() : peekChat());
document.getElementById("chat-new").addEventListener("click", () => {
    sessionStorage.removeItem(CHAT_KEY);
    renderChat();
    chatInput.focus();
});
document.querySelector(".chat-handle").addEventListener("pointerdown", startChatDrag);
document.querySelector(".chat-head").addEventListener("pointerdown", startChatDrag);
chatForm.addEventListener("submit", event => {
    event.preventDefault();
    sendChat(chatInput.value);
});
// The box starts one line tall and grows with the text, up to about four lines
function growChatInput() {
    chatInput.style.height = "auto";
    chatInput.style.height = Math.min(chatInput.scrollHeight, 120) + "px";
}
chatInput.addEventListener("input", growChatInput);
chatInput.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        sendChat(chatInput.value);
    }
});
document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !chatPanel.hidden) closeChat();
});

// Only offered when the assistant is switched on
fetch(`${API_URL}/ai/status`)
    .then(response => response.ok ? response.json() : {enabled: false})
    .then(status => {
        chatFab.hidden = !status.enabled;
        document.body.classList.toggle("has-chat", status.enabled);
        if (status.enabled) closeChat();
    })
    .catch(() => { chatFab.hidden = true; });
