// Home screen for team managers: pick a need (or a position on the pitch), then read plain-language cards.
// Relies on el(), leagueFilter() and openProfile() from script.js.

const RESULT_TITLES = {
    goalscorer: "players who could fix your scoring",
    creator: "players who could create more chances",
    ball_winner: "midfielders who win the ball back",
    centre_back: "centre-backs who stop goals",
};

const homeState = {role: "goalscorer", position: null, label: null};

// ---------- Views: the manager home and the advanced tools ----------
const ADVANCED_ANCHORS = ["advanced", "dashboard", "discovery", "find-player", "comparison", "leaderboard"];

function showView() {
    const anchor = location.hash.replace("#", "");
    const advanced = ADVANCED_ANCHORS.includes(anchor);
    document.getElementById("home-view").hidden = advanced;
    document.getElementById("advanced-view").hidden = !advanced;
    document.querySelectorAll("[data-view-link]").forEach(link => {
        const current = (link.dataset.viewLink === "advanced") === advanced;
        if (current) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
    });
}

window.addEventListener("hashchange", showView);

// ---------- Step 1: need cards or the pitch ----------
function setPressed(selector, chosen) {
    document.querySelectorAll(selector).forEach(button => button.setAttribute("aria-pressed", String(button === chosen)));
}

document.querySelectorAll(".mode-button").forEach(button => {
    button.addEventListener("click", () => {
        setPressed(".mode-button", button);
        const pitch = button.dataset.mode === "pitch";
        document.getElementById("need-panel").hidden = pitch;
        document.getElementById("pitch-panel").hidden = !pitch;
    });
});

document.querySelectorAll(".need-card").forEach(card => {
    card.addEventListener("click", () => {
        setPressed(".need-card", card);
        Object.assign(homeState, {role: card.dataset.role, position: null, label: null});
        searchHome();
    });
});

document.querySelectorAll(".pitch-spot").forEach(spot => {
    spot.addEventListener("click", () => {
        setPressed(".pitch-spot", spot);
        if (!spot.dataset.role) {
            showHomeMessage(`We don't rank ${spot.dataset.label.toLowerCase()}s yet. Try another position.`);
            document.getElementById("home-results-title").textContent = `${spot.dataset.label}s`;
            return;
        }
        Object.assign(homeState, {role: spot.dataset.role, position: spot.dataset.position, label: spot.dataset.label});
        searchHome();
        document.getElementById("home-results-title").scrollIntoView({behavior: "smooth", block: "start"});
    });
});

document.getElementById("home-search").addEventListener("click", searchHome);

// ---------- Search and cards ----------
function showHomeMessage(text) {
    const results = document.getElementById("home-results");
    results.replaceChildren(el("p", "home-message", text));
}

async function searchHome() {
    const params = new URLSearchParams({role: homeState.role, limit: "9", minimum_minutes: document.getElementById("home-minutes").value});
    const {competition, season} = leagueFilter(document.getElementById("home-league").value);
    if (competition) params.set("competition", competition);
    if (season) params.set("season", season);
    const skip = leagueFilter(document.getElementById("home-exclude").value).competition;
    if (skip) params.set("exclude_competition", skip);
    const nationality = document.getElementById("home-nationality").value.trim();
    if (nationality) params.set("nationality", nationality);
    if (homeState.position) params.set("position", homeState.position);

    showHomeMessage("Finding players...");

    try {
        const response = await fetch(`${API_URL}/scouting/search?${params}`);
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not find players.");

        const what = homeState.label ? `${homeState.label.toLowerCase()}s for you` : RESULT_TITLES[homeState.role];
        document.getElementById("home-results-title").textContent = data.candidates.length ? `${data.candidates.length} ${what}` : `No ${what} yet`;

        if (!data.candidates.length) {
            showHomeMessage("Nobody matches yet. Try all leagues, or fewer games played.");
            return;
        }
        document.getElementById("home-results").replaceChildren(...data.candidates.map(playerCard));
    } catch (error) {
        showHomeMessage(error.message);
        console.error(error);
    }
}

function dotRow(rating) {
    const row = el("div", "dot-row");
    row.append(el("span", "dot-label", rating.label));

    const dots = el("span", "dots");
    dots.setAttribute("role", "img");
    dots.setAttribute("aria-label", `${rating.dots} out of 10`);
    for (let i = 0; i < 10; i++) dots.append(el("span", i < rating.dots ? "dot dot-on" : "dot"));
    row.append(dots, el("span", "dot-band", rating.band));
    return row;
}

function playerCard(player) {
    const card = el("article", "player-card");

    const top = el("div", "player-card-top");
    const who = el("div");
    who.append(el("h4", "player-card-name", player.name), el("p", "player-card-club", `${player.team} · ${player.competition} · ${player.season}`));
    const fit = el("span", "fit-badge", `${Math.round(player.score)}/100 fit`);
    fit.title = "How well the player fits this need, against players in the same position in their league";
    top.append(who, fit);

    const facts = el("ul", "player-card-facts");
    player.facts.forEach(fact => facts.append(el("li", null, fact)));

    const ratings = el("div", "player-card-ratings");
    player.ratings.forEach(rating => ratings.append(dotRow(rating)));

    const actions = el("div", "player-card-actions");
    const profile = el("button", "primary-button", "See full profile");
    profile.type = "button";
    profile.addEventListener("click", () => openProfile(player.name));
    actions.append(profile);

    card.append(top, el("p", "player-card-headline", player.headline), facts, ratings, actions);
    return card;
}

document.addEventListener("DOMContentLoaded", () => {showView(); searchHome();});
