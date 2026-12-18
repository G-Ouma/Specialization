const API_URL = "";
let currentPage = 0;
const pageSize = 10;
let currentFilters = {};

// Load players when the page opens
document.addEventListener("DOMContentLoaded", () => {loadPlayers(); updateDashboard(); loadLeagues()});

const LEAGUE_SEPARATOR = "||";

// Fill every league dropdown from the competitions and seasons that have data
async function loadLeagues() {
    try {
        const response = await fetch(`${API_URL}/competitions`);
        if (!response.ok) throw new Error("Could not retrieve leagues.");
        const leagues = await response.json();

        document.querySelectorAll(".league-select").forEach(select => {
            leagues.forEach(league => {
                const label = `${league.competition}${league.country ? ` (${league.country})` : ""}, ${league.season}`;
                select.appendChild(new Option(label, `${league.competition}${LEAGUE_SEPARATOR}${league.season}`));
            });
        });
    } catch (error) {console.error(error);}
}

// "Premier League||2015-16" -> {competition, season}
function leagueFilter(value) {
    if (!value) return {};
    const [competition, season] = value.split(LEAGUE_SEPARATOR);
    return {competition, season};
}

function leagueLabel(player) {
    return [player.competition, player.season].filter(Boolean).join(" ");
}

async function loadPlayers() {
    currentPage = 0;
    currentFilters = {};
    await fetchPlayerPage();
}


// Return key performance metrics based on the player's position
function getPositionMetrics(player) {
    const position = (player.position || "").toUpperCase();

    if (["GK", "GOALKEEPER"].includes(position)) {
        return [];
    }

    if (["CB", "CENTRE BACK", "CENTER BACK"].includes(position)) {
        return [
            ["Tackles Won", player.tackles_won],
            ["Interceptions", player.interceptions],
            ["Clearances", player.clearances],
            ["Blocks", player.blocks],
            ["Aerial Duel Success", player.aerial_duels_success_rate, "%"]
        ];
    }

    if (["LB", "RB", "FB", "FULLBACK", "FULL BACK"].includes(position)) {
        return [
            ["Tackles Won", player.tackles_won],
            ["Interceptions", player.interceptions],
            ["Crosses", player.crosses],
            ["Cross Accuracy", player.cross_accuracy, "%"],
            ["Assists", player.assists]
        ];
    }

    if (["AM", "CAM", "ATTACKING MIDFIELDER"].includes(position)) {
        return [
            ["Goals", player.goals],
            ["Assists", player.assists],
            ["Key Passes", player.key_passes],
            ["Chances Created", player.chances_created],
            ["Progressive Passes", player.progressive_passes_complete]
        ];
    }

    if (["DM", "CDM", "CM", "MID", "MIDFIELDER"].includes(position)) {
        return [
            ["Pass Accuracy", player.pass_accuracy, "%"],
            ["Key Passes", player.key_passes],
            ["Chances Created", player.chances_created],
            ["Progressive Passes", player.progressive_passes_complete],
            ["Interceptions", player.interceptions]
        ];
    }

    if (["LW", "RW", "LM", "RM", "WINGER"].includes(position)) {
        return [
            ["Goals", player.goals],
            ["Assists", player.assists],
            ["Dribbles", player.dribbles],
            ["Cross Accuracy", player.cross_accuracy, "%"],
            ["Chances Created", player.chances_created]
        ];
    }

    if (["ST", "CF", "FW", "STRIKER", "FORWARD"].includes(position)) {
        return [
            ["Goals", player.goals],
            ["Goals per 90", player.goals_per_90],
            ["Shots", player.shots],
            ["Box Touches", player.box_touches],
            ["Assists", player.assists]
        ];
    }

    return [
        ["Goals", player.goals],
        ["Assists", player.assists],
        ["Pass Accuracy", player.pass_accuracy, "%"]
    ];
}


// Display players in the table
function displayPlayers(players) {
    const tableBody = document.getElementById("players-table");

    tableBody.innerHTML = "";

    players.forEach(player => {
        const row = document.createElement("tr");

        const metrics = getPositionMetrics(player).filter(([label, value]) => value !== null && value !== undefined);
        const metricsHTML = metrics.length ? metrics.map(([label, value, suffix = ""]) => `${label}: ${value}${suffix}`).join(" | ") : (["GK", "GOALKEEPER"].includes((player.position || "").toUpperCase()) ? "Goalkeeper statistics unavailable" : "No relevant statistics available");

        row.innerHTML = `
            <td>
                <a href="#" class="player-profile-link"
                data-player="${encodeURIComponent(player.name)}">
                    ${esc(player.name)}
                </a>
            </td>
            <td>${esc(player.position || "Unknown")}</td>
            <td>${esc(player.team || "")}</td>
            <td>${esc(leagueLabel(player))}</td>
            <td>${esc(metricsHTML)}</td>
        `;

        tableBody.appendChild(row);
    });
}


// Update dashboard statistics
async function updateDashboard() {
    try {
        const response = await fetch(`${API_URL}/dashboard`);

        if (!response.ok) {throw new Error("Could not retrieve dashboard statistics.");}

        const stats = await response.json();

        document.getElementById("total-players").textContent = stats.total_players;

        document.getElementById("top-goals").textContent = stats.top_goals;

        document.getElementById("total-competitions").textContent = stats.total_competitions;

    } catch (error) {console.error(error);}
}


// Search players
document.getElementById("search-button").addEventListener("click", searchPlayers);
document.getElementById("previous-page").addEventListener("click", () => {if (currentPage > 0) {currentPage--; fetchPlayerPage();}});

document.getElementById("next-page").addEventListener("click", () => {currentPage++; fetchPlayerPage(); });

async function searchPlayers() {
    currentPage = 0;

    currentFilters = {
        name: document.getElementById("player-name").value.trim(),
        position: document.getElementById("player-position").value,
        ...leagueFilter(document.getElementById("player-league").value)
    };

    await fetchPlayerPage();
}


async function fetchPlayerPage() {
    const statusMessage = document.getElementById("status-message");
    const tableBody = document.getElementById("players-table");

    statusMessage.textContent = "Loading players...";
    tableBody.innerHTML = "";

    const params = new URLSearchParams({skip: currentPage * pageSize, limit: pageSize});

    Object.entries(currentFilters).forEach(([key, value]) => {if (value) {params.append(key, value);}});

    try {
        const response = await fetch(
            `${API_URL}/players?${params}`
        );

        if (!response.ok) {
            throw new Error("Could not retrieve players.");
        }

        
        const players = await response.json();

        const countResponse = await fetch(`${API_URL}/players/count?${params}`);

        if (!countResponse.ok) {throw new Error("Could not retrieve player count.");}

        const countData = await countResponse.json();
        const totalPlayers = countData.total;
        document.getElementById("search-summary").textContent = `${totalPlayers} player${totalPlayers === 1 ? "" : "s"} found.`;

        displayPlayers(players);

        const firstPlayer = totalPlayers === 0
            ? 0
            : currentPage * pageSize + 1;

        const lastPlayer = currentPage * pageSize + players.length;

        statusMessage.textContent =`Showing ${firstPlayer}–${lastPlayer} of ${totalPlayers} players.`;

        document.getElementById("page-info").textContent = `Page ${currentPage + 1}`;

        document.getElementById("previous-page").disabled = currentPage === 0;

        document.getElementById("next-page").disabled = players.length < pageSize;

    } catch (error) {
        statusMessage.textContent = "Unable to retrieve players.";
        console.error(error);
    }
}


const MINIMUM_MINUTES = 450;
const RATE_STATISTICS = new Set(["goals_per_90", "assists_per_90", "pass_accuracy"]);

async function loadLeaderboard() {
    const statistic = document.getElementById("leaderboard-statistic").value;
    const limit = document.getElementById("leaderboard-limit").value;

    const resultsContainer = document.getElementById("leaderboard-results");

    if (!limit || Number(limit) < 1) {
        resultsContainer.textContent = "Enter a valid player limit.";
        return;
    }

    resultsContainer.textContent = "Generating leaderboard...";

    const position = document.getElementById("leaderboard-position").value;
    const params = new URLSearchParams({statistic: statistic, limit: limit});
    if (position) params.append("position", position);
    const minimumMinutes = document.getElementById("leaderboard-minutes").value;
    if (minimumMinutes !== "") params.append("minimum_minutes", minimumMinutes);
    Object.entries(leagueFilter(document.getElementById("leaderboard-league").value)).forEach(([key, value]) => params.append(key, value));

    try {
        const response = await fetch(`${API_URL}/players/leaderboard?${params}`);

        const data = await response.json();

        if (!response.ok) {throw new Error(data.detail || "Could not generate leaderboard.");}

        let table = `
            <table>
                <thead>
                    <tr>
                        <th>Rank</th>
                        <th>Player</th>
                        <th>Position</th>
                        <th>Team</th>
                        <th>League</th>
                        <th>Minutes</th>
                        <th>${esc(statistic.replaceAll("_", " "))}</th>
                    </tr>
                </thead>
                <tbody>
        `;

        data.forEach((player, index) => {
            table += `
                <tr>
                    <td>${index + 1}</td>
                    <td>${esc(player.name)}</td>
                    <td>${esc(player.position || "Unknown")}</td>
                    <td>${esc(player.team || "")}</td>
                    <td>${esc(leagueLabel(player))}</td>
                    <td>${esc(player.minutes == null ? "N/A" : Math.round(player.minutes))}</td>
                    <td>${esc(player.value ?? "N/A")}</td>
                </tr>
            `;
        });

        table += `
                </tbody>
            </table>
        `;

        if (!data.length) table = "<p>No players match these settings.</p>";
        if (minimumMinutes !== "") table += `<p class="cmp-note">Only players with at least ${esc(minimumMinutes)} minutes.</p>`;
        else if (RATE_STATISTICS.has(statistic)) table += `<p class="cmp-note">Rates only include players with at least ${MINIMUM_MINUTES} minutes, so a short cameo can't top the board. For a short tournament, lower the minimum minutes.</p>`;

        resultsContainer.innerHTML = table;

    } catch (error) {
        resultsContainer.textContent = error.message;
        console.error(error);
    }
}


document.getElementById("players-table").addEventListener("click", (event) => {
    const link = event.target.closest(".player-profile-link");
    if (!link) return;
    event.preventDefault();
    openProfile(decodeURIComponent(link.dataset.player));
});

document.getElementById("find-results").addEventListener("click", (event) => {
    const link = event.target.closest(".find-profile-link");
    if (!link) return;
    event.preventDefault();
    openProfile(decodeURIComponent(link.dataset.player));
});

async function openProfile(playerName) {
    const profileSection = document.getElementById("player-profile");
    const profileContent = document.getElementById("profile-content");

    profileSection.style.display = "block";
    profileContent.textContent = "Loading player profile...";

    try {
        const response = await fetch(`${API_URL}/players/${encodeURIComponent(playerName)}/profile`);

        const data = await response.json();

        if (!response.ok) {throw new Error(data.detail || "Could not load player profile.");}

        renderPlayerProfile(data);

        profileSection.scrollIntoView({ behavior: "smooth" });

    } catch (error) {
        profileContent.textContent = error.message;
        console.error(error);
    }
}



// ---------- Helpers ----------
function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
}

function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
}

// Rank 1 of N => 100th percentile, last place => 0. Each metric has its own N, since players missing a value are left out.
function toPercentile(rank, total) {
    if (!rank || !total) return null;
    if (total < 2) return 100;
    return Math.max(0, Math.min(100, Math.round(100 * (1 - (rank - 1) / (total - 1)))));
}

function metricPeers(ranking, rankField, fallback) {
    return ranking[rankField.replace(/_rank$/, "_total")] ?? fallback;
}

function percentileClass(p) {
    if (p === null) return "p-none";
    if (p >= 75) return "p-high";
    if (p >= 50) return "p-good";
    if (p >= 25) return "p-mid";
    return "p-low";
}

// [label, statistic field, positional-ranking field | null, suffix]
const PROFILE_PANELS = [
    ["Attacking Play", [
        ["Goals", "goals"],
        ["Assists", "assists"],
        ["Shots", "shots"],
        ["Goals per 90", "goals_per_90", "goals_rank"],
        ["Assists per 90", "assists_per_90", "assists_rank"],
        ["Shots per 90", "shots_per_90"],
        ["Dribbles per 90", "dribbles_per_90", "dribbles_rank"],
        ["Box touches", "box_touches"]
    ]],
    ["Passing & Creativity", [
        ["Pass accuracy", "pass_accuracy", "passing_accuracy_rank", "%"],
        ["Key passes", "key_passes"],
        ["Chances created", "chances_created"],
        ["Chances created per 90", "chances_created_per_90", "chances_created_rank"],
        ["Progressive passes", "progressive_passes_complete"],
        ["Passes completed", "passes_complete"],
        ["Box carries", "box_carries"]
    ]],
    ["Defensive Performance", [
        ["Tackles won per 90", "tackles_won_per_90", "tackles_won_rank"],
        ["Interceptions per 90", "interceptions_per_90", "interceptions_rank"],
        ["Aerial duels won per 90", "aerial_duels_won_per_90", "aerial_duels_won_rank"],
        ["Aerial success", "aerial_duels_success_rate", null, "%"],
        ["Tackle success", "tackle_success_rate", null, "%"],
        ["Clearances", "clearances"],
        ["Blocks", "blocks"]
    ]],
    ["Crossing & Discipline", [
        ["Crosses completed", "crosses_complete"],
        ["Cross accuracy", "cross_accuracy", null, "%"],
        ["Fouls committed", "fouls_committed"],
        ["Yellow cards", "yellow_cards"],
        ["Red cards", "red_cards"]
    ]]
];

function buildPanel(title, rows, stats, ranking, total) {
    const panel = el("div", "profile-panel");
    panel.appendChild(el("h3", "", title));

    rows.forEach(([label, field, rankField, suffix = ""]) => {
        const value = stats[field];
        const metricTotal = rankField ? metricPeers(ranking, rankField, total) : total;
        const percentile = rankField ? toPercentile(ranking[rankField], metricTotal) : null;
        // Percent-based stats with no ranking still get a neutral bar on a 0-100 scale
        const width = percentile !== null ? percentile : (suffix === "%" && value != null ? Math.min(100, value) : 0);

        const row = el("div", "bar-row");
        row.appendChild(el("span", "bar-label", label));

        const track = el("div", "bar-track");
        const fill = el("div", `bar-fill ${percentileClass(percentile)}`);
        fill.style.width = `${width}%`;
        track.appendChild(fill);
        if (percentile !== null) track.title = `${percentile}th percentile among ${metricTotal} players in this position`;
        row.appendChild(track);

        row.appendChild(el("span", "bar-value", value == null ? "N/A" : `${Number.isFinite(value) ? Math.round(value * 100) / 100 : value}${suffix}`));
        panel.appendChild(row);
    });

    return panel;
}

function renderPlayerProfile(data) {
    const profileContent = document.getElementById("profile-content");
    profileContent.innerHTML = "";

    const stats = data.statistics || {};
    const ranking = data.positional_ranking || {};
    const total = ranking.players_in_position ?? 0;

    // Percentiles derived from positional rankings
    const ranked = PROFILE_PANELS.flatMap(([, rows]) => rows)
        .filter(([, , rankField]) => rankField)
        .map(([label, field, rankField]) => ({label, value: stats[field], percentile: toPercentile(ranking[rankField], metricPeers(ranking, rankField, total))}))
        .filter(item => item.percentile !== null);

    // A player under the minutes threshold is shown their bars, but gets no overall rating or tags
    const rated = ranking.qualified !== false;
    const average = rated && ranked.length ? Math.round(ranked.reduce((sum, item) => sum + item.percentile, 0) / ranked.length) : null;
    const strengths = !rated ? [] : ranked.filter(item => item.percentile >= 80 && Number(item.value) > 0);
    const weaknesses = !rated ? [] : ranked.filter(item => item.percentile <= 25);

    const layout = el("div", "profile-layout");

    // Identity sidebar
    const sidebar = el("aside", "profile-sidebar");
    sidebar.appendChild(el("h2", "", data.name));
    sidebar.appendChild(el("p", "player-position", data.position || "Position unavailable"));
    sidebar.appendChild(el("p", "", data.team || "Team unavailable"));
    sidebar.appendChild(el("p", "", data.competition || "Competition unavailable"));
    sidebar.appendChild(el("p", "", data.season || "Season unavailable"));

    const rating = el("div", `rating-badge ${percentileClass(average)}`, average === null ? "N/A" : average);
    rating.title = "Average positional percentile";
    sidebar.appendChild(rating);
    sidebar.appendChild(el("p", "rating-caption", `Average percentile vs ${total} ${data.position || "players"}`));
    if (ranking.qualified === false) {
        sidebar.appendChild(el("p", "minutes-warning", `Fewer than ${ranking.minimum_minutes} minutes played, so these rankings rest on a small sample.`));
    }

    const facts = el("div", "sidebar-facts");
    [["Goals", stats.goals], ["Assists", stats.assists], ["Matches", stats.matches], ["Minutes", stats.estimated_minutes]]
        .forEach(([label, value]) => facts.appendChild(el("span", "", `${label} ${value ?? "N/A"}`)));
    sidebar.appendChild(facts);

    const addTags = (heading, items, cls) => {
        sidebar.appendChild(el("h4", "", heading));
        const group = el("div", "tag-group");
        if (!items.length) group.appendChild(el("span", "tag tag-none", rated ? "None identified" : "Not rated: too few minutes"));
        items.forEach(item => group.appendChild(el("span", `tag ${cls}`, item.label)));
        sidebar.appendChild(group);
    };
    addTags("Strengths", strengths, "tag-strength");
    addTags("Weaknesses", weaknesses, "tag-weakness");

    // Percentile panels
    const panels = el("div", "profile-panels");
    PROFILE_PANELS.forEach(([title, rows]) => panels.appendChild(buildPanel(title, rows, stats, ranking, total)));

    const note = el("p", "profile-note", `Coloured bars show per-90 percentiles among players in the same position, league and season with at least ${ranking.minimum_minutes ?? 450} minutes. Grey bars have no ranking available.`);

    const main = el("div", "profile-main");
    main.appendChild(panels);
    main.appendChild(note);

    layout.appendChild(sidebar);
    layout.appendChild(main);
    profileContent.appendChild(layout);
}

document.getElementById("close-profile").addEventListener("click", () => {document.getElementById("player-profile").style.display = "none";});

// Leaderboard button (was not connected before)
document.getElementById("leaderboard-button").addEventListener("click", loadLeaderboard);

// Leaderboard offers the same positions as player discovery
document.querySelectorAll("#player-position option[value]:not([value=''])").forEach(option => {
    document.getElementById("leaderboard-position").appendChild(new Option(option.textContent, option.value));
});

// Light / dark theme toggle
const themeToggle = document.getElementById("theme-toggle");

function syncThemeButton() {
    themeToggle.textContent = document.documentElement.dataset.theme === "dark" ? "Light mode" : "Dark mode";
}

themeToggle.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("theme", next); } catch (error) {}
    syncThemeButton();
});

syncThemeButton();


// ---------- Find a player for a squad gap ----------
const METRIC_LABELS = {
    goals_per_90: "Goals/90", shots_per_90: "Shots/90", box_touches_per_90: "Box touches/90",
    assists_per_90: "Assists/90", chances_created_per_90: "Chances/90", dribbles_per_90: "Dribbles/90",
    progressive_passes_complete_per_90: "Prog. passes/90", tackles_won_per_90: "Tackles won/90",
    interceptions_per_90: "Interceptions/90", ball_won_opponent_per_90: "Ball won high/90",
    pass_accuracy: "Pass %", aerial_duels_success_rate: "Aerial %", clearances_per_90: "Clearances/90",
    tackle_success_rate: "Tackle %"
};

async function loadRoles() {
    try {
        const response = await fetch(`${API_URL}/scouting/roles`);
        if (!response.ok) throw new Error("Could not retrieve roles.");
        const roles = await response.json();
        const select = document.getElementById("find-role");
        roles.forEach(role => select.appendChild(new Option(role.label, role.role)));
    } catch (error) {console.error(error);}
}

async function findCandidates() {
    const resultsContainer = document.getElementById("find-results");
    const params = new URLSearchParams({role: document.getElementById("find-role").value, limit: 15});

    const only = leagueFilter(document.getElementById("find-league").value);
    if (only.competition) {params.append("competition", only.competition); params.append("season", only.season);}

    const exclude = leagueFilter(document.getElementById("find-exclude").value);
    if (exclude.competition) params.append("exclude_competition", exclude.competition);

    const nationality = document.getElementById("find-nationality").value.trim();
    if (nationality) params.append("nationality", nationality);

    const minutes = document.getElementById("find-minutes").value;
    if (minutes !== "") params.append("minimum_minutes", minutes);

    resultsContainer.textContent = "Finding candidates...";

    try {
        const response = await fetch(`${API_URL}/scouting/search?${params}`);
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not find candidates.");

        if (!data.candidates.length) {
            resultsContainer.textContent = "No players match these settings. Try fewer filters or lower the minimum minutes.";
            return;
        }

        const metrics = Object.keys(data.candidates[0].metrics);
        const header = metrics.map(metric => `<th>${esc(METRIC_LABELS[metric] || metric)}</th>`).join("");
        const rows = data.candidates.map((player, index) => `
            <tr>
                <td>${index + 1}</td>
                <td><span class="score-pill ${percentileClass(player.score)}">${esc(Math.round(player.score))}</span></td>
                <td><a href="#" class="player-profile-link find-profile-link" data-player="${encodeURIComponent(player.name)}">${esc(player.name)}</a><br><small>${esc(player.position || "")}${player.nationality ? `, ${esc(player.nationality)}` : ""}</small></td>
                <td>${esc(player.team)}</td>
                <td>${esc(`${player.competition} ${player.season}`)}</td>
                <td>${esc(Math.round(player.minutes))}</td>
                ${metrics.map(metric => `<td>${esc(player.metrics[metric] ?? "N/A")}</td>`).join("")}
            </tr>`).join("");

        resultsContainer.innerHTML = `
            <table>
                <thead><tr><th>#</th><th>Score</th><th>Player</th><th>Team</th><th>League</th><th>Minutes</th>${header}</tr></thead>
                <tbody>${rows}</tbody>
            </table>
            <p class="cmp-note">${esc(data.label)}: ${esc(data.positions.join(", "))} with at least ${esc(data.minimum_minutes)} minutes. Score = weighted average of the player's percentiles on these stats, against the same role in their league and season.</p>`;
    } catch (error) {
        resultsContainer.textContent = error.message;
        console.error(error);
    }
}

document.getElementById("find-button").addEventListener("click", findCandidates);
document.addEventListener("DOMContentLoaded", loadRoles);
