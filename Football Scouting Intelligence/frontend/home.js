// Home screen for team managers: pick a need (or a position on the pitch), then read plain-language cards.
// Relies on el() and leagueFilter() from script.js.

const RESULT_TITLES = {
    goalscorer: "players who could fix your scoring",
    creator: "players who could create more chances",
    ball_winner: "midfielders who win the ball back",
    centre_back: "centre-backs who stop goals",
    progressor: "players who move the ball forward",
    crosser: "players who deliver crosses",
    tackler: "players who win their tackles",
    target_man: "strikers who win headers up front",
    ball_keeper: "midfielders who keep the ball",
    goalkeeper: "goalkeepers who keep goals out",
};

const HOME_PAGE_SIZE = 9;
// No need is picked until the scout taps a card. `role` is also the need saved with each shortlisted player.
const homeState = {role: null, position: null, label: null, limit: HOME_PAGE_SIZE};

function showHomePrompt() {
    document.getElementById("home-results-title").textContent = "Pick what your team needs";
    document.getElementById("home-results-note").textContent = "Tap a card above, or a position on the pitch, and we'll list the players who fit.";
    document.getElementById("home-more").hidden = true;
    showHomeMessage("No card picked yet.");
}

// ---------- Views: the manager home and the advanced tools ----------
const ADVANCED_ANCHORS = ["advanced", "dashboard", "discovery", "find-player", "leaderboard", "scout-table"];

function showView() {
    let anchor = location.hash.replace("#", "");
    if (anchor === "comparison") anchor = "compare";  // old link to the advanced comparison
    const view = ADVANCED_ANCHORS.includes(anchor) ? "advanced"
        : anchor.startsWith("report/") ? "report"
        : anchor === "shortlist" ? "shortlist"
        : anchor === "compare" || anchor.startsWith("compare/") ? "compare"
        : "home";

    ["home", "report", "compare", "shortlist", "advanced"].forEach(name => {
        document.getElementById(`${name}-view`).hidden = name !== view;
    });
    document.querySelectorAll("[data-view-link]").forEach(link => {
        const current = link.dataset.viewLink === view || (view === "report" && link.dataset.viewLink === "home");
        if (current) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
    });

    if (view === "report") openReport(decodeURIComponent(anchor.slice("report/".length)));
    if (view === "shortlist") renderShortlist();
    if (view === "advanced") openScoutTable();
    if (view === "compare") openCompare(anchor.slice("compare/".length));
    if (view !== "report") document.title = "Football Scouting Intelligence";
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
        newHomeSearch();
        // On a phone the results are far below the cards, so take the scout there
        if (matchMedia("(max-width: 700px)").matches) {
            document.getElementById("home-results-title").scrollIntoView({behavior: "smooth", block: "start"});
        }
    });
});

document.getElementById("home-search").addEventListener("click", newHomeSearch);
document.getElementById("home-gems").addEventListener("change", newHomeSearch);
document.getElementById("home-more").addEventListener("click", () => {
    homeState.limit += HOME_PAGE_SIZE;
    searchHome();
});

// ---------- Search and cards ----------
function showHomeMessage(text) {
    const results = document.getElementById("home-results");
    results.replaceChildren(el("p", "home-message", text));
}

// A new search starts again from the top 9; "Show more" keeps the search and asks for more
function newHomeSearch() {
    homeState.limit = HOME_PAGE_SIZE;
    searchHome();
}

async function searchHome() {
    if (!homeState.role) return showHomePrompt();
    const gemsOnly = document.getElementById("home-gems").checked;
    document.getElementById("home-results-note").textContent = gemsOnly
        ? "Players at less attacking teams who do more than their team would predict. The fit score allows for the team."
        : "Ranked against players in the same position in their own league.";
    const params = new URLSearchParams({role: homeState.role, limit: String(homeState.limit), minimum_minutes: document.getElementById("home-minutes").value});
    const {competition, season} = leagueFilter(document.getElementById("home-league").value);
    if (competition) params.set("competition", competition);
    if (season) params.set("season", season);
    const skip = leagueFilter(document.getElementById("home-exclude").value).competition;
    if (skip) params.set("exclude_competition", skip);
    const nationality = document.getElementById("home-nationality").value.trim();
    if (nationality) params.set("nationality", nationality);
    if (homeState.position) params.set("position", homeState.position);
    if (gemsOnly) params.set("hidden_gems", "true");

    // Keep the cards on screen while more are loading
    if (homeState.limit === HOME_PAGE_SIZE) showHomeMessage("Finding players...");
    else document.getElementById("home-more").textContent = "Loading...";

    try {
        const response = await fetch(`${API_URL}/scouting/search?${params}`);
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not find players.");

        const what = homeState.label ? `${homeState.label.toLowerCase()}s for you` : RESULT_TITLES[homeState.role];
        const shown = data.candidates.length;
        document.getElementById("home-results-title").textContent = !shown ? `No ${what} yet`
            : shown < data.total ? `Top ${shown} of ${data.total} ${what}`
            : `${shown} ${what}`;

        const more = document.getElementById("home-more");
        more.hidden = shown >= data.total;
        more.textContent = `Show ${Math.min(HOME_PAGE_SIZE, data.total - shown)} more`;

        if (!shown) {
            showHomeMessage(gemsOnly
                ? "No hidden gems for these choices. Try all leagues, or untick Hidden gems only."
                : "Nobody matches yet. Try all leagues, or fewer games played.");
            return;
        }
        document.getElementById("home-results").replaceChildren(...data.candidates.map(player => playerCard(player, gemsOnly)));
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

// The playing style as a small label; hovering says what it means
function styleChip(style) {
    const chip = el("span", "style-chip", style.label);
    chip.title = `Playing style: ${style.about}`;
    return chip;
}

// The model in app/gems.py says why the player is a hidden gem
function gemChip(gem) {
    const chip = el("span", "style-chip gem-chip", "Hidden gem");
    chip.title = gem.reason;
    return chip;
}

function playerCard(player, gemsOnly) {
    const card = el("article", "player-card");

    const top = el("div", "player-card-top");
    const who = el("div");
    who.append(el("h4", "player-card-name", player.name), el("p", "player-card-club", `${player.team} · ${player.competition} · ${player.season}`));
    const fit = el("span", "fit-badge", `${Math.round(gemsOnly ? player.hidden_gem.score : player.score)}/100 fit`);
    fit.title = gemsOnly
        ? "How well the player fits this need, after allowing for how good their team is"
        : "How well the player fits this need, against players in the same position in their league";
    top.append(who, fit);

    const facts = el("ul", "player-card-facts");
    player.facts.forEach(fact => facts.append(el("li", null, fact)));

    const ratings = el("div", "player-card-ratings");
    player.ratings.forEach(rating => ratings.append(dotRow(rating)));

    const actions = el("div", "player-card-actions");
    const profile = el("a", "primary-button", "Read scout report");
    profile.href = `#report/${encodeURIComponent(player.name)}`;
    actions.append(profile, shortlistButton({...player, need: homeState.role}));

    card.append(top);
    const chips = el("div", "card-chips");
    if (player.style) chips.append(styleChip(player.style));
    if (player.hidden_gem) chips.append(gemChip(player.hidden_gem));
    if (chips.children.length) card.append(chips);
    if (gemsOnly) card.append(el("p", "gem-reason", player.hidden_gem.reason));
    card.append(el("p", "player-card-headline", player.headline), facts, ratings, actions);
    return card;
}

// ---------- Scout report ----------
let cameFromResults = false;
document.getElementById("home-results").addEventListener("click", event => {
    if (event.target.closest("a.primary-button")) cameFromResults = true;
});

document.getElementById("report-back").addEventListener("click", () => {
    if (cameFromResults) history.back();
    else location.hash = "home";
});
document.getElementById("report-print").addEventListener("click", () => window.print());

async function openReport(name) {
    const content = document.getElementById("report-content");
    content.replaceChildren(el("p", "home-message", "Loading the scout report..."));
    window.scrollTo(0, 0);

    try {
        const response = await fetch(`${API_URL}/players/${encodeURIComponent(name)}/report`);
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not load the scout report.");
        renderReport(data);
        syncReportShortlist(data);
        document.getElementById("report-compare").href = `#compare/${encodeURIComponent(data.name)}`;
        document.title = `${data.name} · Scout report`;
    } catch (error) {
        content.replaceChildren(el("p", "home-message", error.message));
        console.error(error);
    }
}

function reportList(title, items, cls, empty) {
    const box = el("section", `report-list ${cls}`);
    box.append(el("h3", null, title));
    const list = el("ul");
    (items.length ? items : [empty]).forEach(item => list.append(el("li", null, item)));
    box.append(list);
    return box;
}

function compareRow(rating) {
    const row = el("div", "compare-row");
    const track = el("div", "compare-track");
    track.setAttribute("role", "img");
    track.setAttribute("aria-label", `${rating.label}: ${rating.band}`);
    const fill = el("span", "compare-fill");
    const p = rating.percentile ?? 0;
    fill.style.width = `${p}%`;
    fill.classList.add(p >= 75 ? "is-strong" : p >= 45 ? "is-average" : "is-weak");
    track.append(fill, el("span", "compare-average"));
    row.append(el("span", "compare-label", rating.label), track, el("span", "compare-band", rating.band));
    return row;
}

function renderReport(data) {
    const content = document.getElementById("report-content");

    const hero = el("header", "report-hero");
    const who = el("div");
    who.append(
        el("p", "report-eyebrow", `Scout report · ${data.position || "Player"} · ${data.season}`),
        el("h2", "report-name", data.name),
        el("p", "report-meta", [data.team, data.competition, data.nationality, data.games ? `${data.games} games, ${data.starts ?? "?"} starts` : null].filter(Boolean).join(" · "))
    );
    const ranked = el("div", "report-ranked");
    ranked.append(el("span", null, "Ranked against"), el("span", "report-ranked-number", String(data.peer_count)), el("span", null, `${data.peers} in ${data.competition}`));
    hero.append(who, ranked);

    const parts = [hero];

    if (!data.qualified) {
        parts.push(el("p", "minutes-warning", `Only ${Math.round(data.minutes || 0)} minutes played, under the ${data.minimum_minutes} needed for a fair ranking. Treat these numbers with care.`));
    }

    const sentence = el("section", "report-section");
    sentence.append(el("h3", "report-heading", "In one sentence"), el("p", "report-summary", data.summary));
    parts.push(sentence);

    if (data.style) {
        const style = el("section", "report-section");
        const box = el("div", "report-style");
        box.append(
            el("p", "report-style-name", data.style.label),
            el("p", "report-style-about", data.style.about),
            el("p", "report-style-why", `${data.style.match_words}. What sets it apart: ${data.style.defined_by.join(", ").toLowerCase()}.`)
        );
        style.append(el("h3", "report-heading", "Playing style"), box);
        parts.push(style);
    }

    if (data.facts.length) {
        const facts = el("section", "report-facts");
        data.facts.forEach(fact => facts.append(el("p", "report-fact", fact)));
        parts.push(facts);
    }

    const lists = el("div", "report-lists");
    lists.append(
        reportList("Strengths", data.strengths, "is-good", "No standout strengths against this group yet."),
        reportList("Watch out for", data.watch_outs, "is-warn", "Nothing worrying against this group.")
    );
    parts.push(lists);

    const compare = el("section", "report-section");
    compare.append(el("h3", "report-heading", "How they compare"));
    data.ratings.forEach(rating => compare.append(compareRow(rating)));
    compare.append(el("p", "report-note", `The line in the middle is an average ${data.peers.replace(/s$/, "")} in ${data.competition}.`));
    parts.push(compare);

    if (data.ratings.length > 2) parts.push(similarSection(data));

    content.replaceChildren(...parts);
}

document.addEventListener("DOMContentLoaded", () => {showView(); showHomePrompt();});
