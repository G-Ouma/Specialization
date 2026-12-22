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

// A rating as 10 dots, the filled ones in the colour of the score: red is weak,
// grey is average, green is strong (the --score-N colours in style.css)
function ratingDots(rating) {
    const dots = el("span", `dots score-${rating.dots}`);
    dots.setAttribute("role", "img");
    dots.setAttribute("aria-label", `${rating.dots} out of 10`);
    for (let i = 0; i < 10; i++) dots.append(el("span", i < rating.dots ? "dot dot-on" : "dot"));
    return dots;
}

// The playing styles, loaded once for the scout table's filter and the scouting brief
let stylesRequest = null;
function loadStyles() {
    stylesRequest ??= fetch(`${API_URL}/styles`).then(response => {
        if (!response.ok) throw new Error("Could not load the playing styles.");
        return response.json();
    }).catch(error => {
        stylesRequest = null;  // so the next call tries again
        throw error;
    });
    return stylesRequest;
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

// ---------- Floating header and back to top ----------
const toTop = document.getElementById("to-top");
function onPageScroll() {
    const y = window.scrollY;
    // Two thresholds so the header doesn't flicker when it shrinks near the top
    if (y > 80) document.body.classList.add("scrolled");
    else if (y < 20) document.body.classList.remove("scrolled");
    toTop.classList.toggle("is-visible", y > 600);
}
window.addEventListener("scroll", onPageScroll, {passive: true});
toTop.addEventListener("click", () => window.scrollTo({top: 0, behavior: "smooth"}));
onPageScroll();
