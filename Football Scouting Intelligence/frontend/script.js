// Shared helpers for every page: API address, league dropdowns, element builder and theme toggle.
const API_URL = "";
const LEAGUE_SEPARATOR = "||";

document.addEventListener("DOMContentLoaded", loadLeagues);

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
        document.dispatchEvent(new CustomEvent("leagues-loaded", {detail: leagues}));
    } catch (error) {console.error(error);}
}

// "Premier League||2015-16" -> {competition, season}
function leagueFilter(value) {
    if (!value) return {};
    const [competition, season] = value.split(LEAGUE_SEPARATOR);
    return {competition, season};
}

function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
}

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
