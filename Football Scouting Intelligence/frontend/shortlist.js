// Shortlist and side-by-side compare. Saved in this browser until user accounts exist.
// Relies on el() from script.js and the scout report endpoint.

const SHORTLIST_KEY = "scouting-shortlist";
const MAX_COMPARE = 4;

// The need cards on the Find a player page, by key: {goalscorer: {name: "More goals", hint: "A finisher..."}}
const NEEDS = Object.fromEntries([...document.querySelectorAll(".need-card")].map(card => [card.dataset.role, {
    name: card.querySelector(".need-name").textContent.trim(),
    hint: card.querySelector(".need-hint")?.textContent.trim() || "",
}]));

// A saved need is a card key. Older saves kept the card's words, so match those back to the card.
function needKey(value) {
    if (!value) return "";
    if (NEEDS[value]) return value;
    return Object.keys(NEEDS).find(key => String(value).startsWith(NEEDS[key].name)) || "";
}

function needName(key) {
    return NEEDS[key]?.name || "";
}

function getShortlist() {
    try {
        const saved = JSON.parse(localStorage.getItem(SHORTLIST_KEY) || "[]");
        return Array.isArray(saved)
            ? saved.filter(item => item && typeof item.name === "string").map(item => ({...item, need: needKey(item.need)}))
            : [];
    } catch (error) {
        return [];
    }
}

function updateShortlistItem(name, changes) {
    saveShortlist(getShortlist().map(saved => saved.name === name ? {...saved, ...changes} : saved));
}

function saveShortlist(list) {
    localStorage.setItem(SHORTLIST_KEY, JSON.stringify(list));
    updateShortlistCount();
}

function isShortlisted(name) {
    return getShortlist().some(item => item.name === name);
}

function toggleShortlist(player) {
    const list = getShortlist();
    const next = isShortlisted(player.name)
        ? list.filter(item => item.name !== player.name)
        : [...list, {name: player.name, team: player.team, competition: player.competition, need: needKey(player.need), note: ""}];
    saveShortlist(next);
    return isShortlisted(player.name);
}

function updateShortlistCount() {
    document.getElementById("shortlist-count").textContent = String(getShortlist().length);
}

function paintShortlistButton(button, on) {
    button.setAttribute("aria-pressed", String(on));
    button.textContent = on ? "On your shortlist ✓" : "Add to shortlist";
}

// Button for a player card on the home screen
function shortlistButton(player) {
    const button = el("button", "ghost-button shortlist-toggle");
    button.type = "button";
    paintShortlistButton(button, isShortlisted(player.name));
    button.addEventListener("click", () => paintShortlistButton(button, toggleShortlist(player)));
    return button;
}

// The button on the scout report follows the report that is open
let reportPlayer = null;
function syncReportShortlist(report) {
    reportPlayer = {name: report.name, team: report.team, competition: report.competition};
    paintShortlistButton(document.getElementById("report-shortlist"), isShortlisted(report.name));
}

document.getElementById("report-shortlist").addEventListener("click", event => {
    if (reportPlayer) paintShortlistButton(event.currentTarget, toggleShortlist(reportPlayer));
});

// ---------- Shortlist page ----------
function renderShortlistItems(list) {
    const items = document.getElementById("shortlist-items");
    if (!list.length) {
        items.replaceChildren(el("p", "home-message", "Your shortlist is empty. Add players from their card or scout report."));
        return;
    }

    items.replaceChildren(...list.map(item => {
        const box = el("div", "shortlist-item");
        const link = el("a", "shortlist-name", item.name);
        link.href = `#report/${encodeURIComponent(item.name)}`;

        // Found for: the card the player was found with, which the coach report shows
        const needLabel = el("label", "shortlist-field", "Found for");
        const need = el("select", "shortlist-select");
        need.append(new Option("Not set", ""));
        Object.entries(NEEDS).forEach(([key, info]) => need.append(new Option(info.name, key)));
        need.value = item.need;
        need.addEventListener("change", () => {
            updateShortlistItem(item.name, {need: need.value});
            refreshBrief();
        });
        needLabel.append(need);

        // Watch out for: picked from the player's orange ratings once the report loads
        const watch = el("div", "shortlist-field shortlist-watch");
        watch.append(el("span", null, "Watch out for"), el("span", "shortlist-loading", "Loading..."));
        fetchShortlistReport(item.name)
            .then(report => watch.replaceChildren(el("span", null, "Watch out for"), watchDropdown(item, report)))
            .catch(() => watch.replaceChildren(el("span", null, "Watch out for"), el("span", "shortlist-loading", "Could not load ratings")));

        const noteLabel = el("label", "shortlist-field", "Extra notes (optional)");
        const note = el("textarea", "shortlist-note");
        note.rows = 2;
        note.value = item.note || "";
        note.placeholder = "e.g. check fitness, ask about wages";
        note.addEventListener("change", () => updateShortlistItem(item.name, {note: note.value}));
        noteLabel.append(note);

        const remove = el("button", "link-button", "Remove");
        remove.type = "button";
        remove.setAttribute("aria-label", `Remove ${item.name} from the shortlist`);
        remove.addEventListener("click", () => {
            saveShortlist(getShortlist().filter(saved => saved.name !== item.name));
            renderShortlist();
        });

        box.append(link, el("p", "shortlist-club", [item.team, item.competition].filter(Boolean).join(" · ")), needLabel, watch, noteLabel, remove);
        return box;
    }));
}

// ---------- Dropdowns with tick boxes ----------
// options: [{value, label}]; onChange gets the ticked values in option order
function checkDropdown(options, selected, emptyText, onChange) {
    const details = el("details", "check-dropdown");
    const summary = el("summary");
    const panel = el("div", "check-dropdown-panel");
    const paint = () => {
        const chosen = options.filter(option => selected.has(option.value)).map(option => option.short || option.label);
        summary.textContent = chosen.length ? chosen.join(", ") : emptyText;
    };
    options.forEach(option => {
        const label = el("label", "check-dropdown-option");
        const box = el("input");
        box.type = "checkbox";
        box.checked = selected.has(option.value);
        box.addEventListener("change", () => {
            if (box.checked) selected.add(option.value); else selected.delete(option.value);
            paint();
            onChange(options.filter(item => selected.has(item.value)).map(item => item.value));
        });
        label.append(box, el("span", null, option.label));
        panel.append(label);
    });
    if (!options.length) panel.append(el("p", "shortlist-help", emptyText));
    paint();
    details.append(summary, panel);
    return details;
}

// Close an open dropdown when the scout clicks somewhere else
document.addEventListener("click", event => {
    document.querySelectorAll("details.check-dropdown[open]").forEach(details => {
        if (!details.contains(event.target)) details.open = false;
    });
});

// ---------- Watch-outs: the orange ratings ----------
const WATCH_CEILING = 45;  // below this a bar is orange (WEAKNESS_CEILING in app/report.py)
const WATCH_WEAK_SPOT = 25;

function orangeRatings(report) {
    return report.ratings
        .filter(rating => rating.percentile !== null && rating.percentile !== undefined && rating.percentile < WATCH_CEILING)
        .sort((a, b) => a.percentile - b.percentile);
}

// "Beating players: bottom 15% of strikers." Same words as the scout report.
function watchLine(rating, peers) {
    return rating.percentile < WATCH_WEAK_SPOT
        ? `${rating.label}: bottom ${Math.max(1, Math.round(rating.percentile))}% of ${peers}.`
        : `${rating.label}: below average for ${peers}.`;
}

// Every orange rating until the scout unticks some
function chosenWatchOuts(item, report) {
    const orange = orangeRatings(report);
    const picked = Array.isArray(item?.watch) ? orange.filter(rating => item.watch.includes(rating.label)) : orange;
    return picked.map(rating => watchLine(rating, report.peers));
}

function watchDropdown(item, report) {
    const orange = orangeRatings(report);
    const saved = getShortlist().find(entry => entry.name === item.name);
    const selected = new Set(Array.isArray(saved?.watch) ? saved.watch : orange.map(rating => rating.label));
    const options = orange.map(rating => ({value: rating.label, label: watchLine(rating, report.peers), short: rating.label}));
    return checkDropdown(options, selected, orange.length ? "Nothing picked" : "No weak ratings", values => updateShortlistItem(item.name, {watch: values}));
}

// Reports are fetched once per player and shared with the coach report
const shortlistReports = new Map();
function fetchShortlistReport(name) {
    if (!shortlistReports.has(name)) {
        shortlistReports.set(name, (async () => {
            const response = await fetch(`${API_URL}/players/${encodeURIComponent(name)}/report`);
            const data = await response.json();
            if (!response.ok) throw new Error(`${name}: ${data.detail || "could not load"}`);
            return data;
        })().catch(error => {
            shortlistReports.delete(name);
            throw error;
        }));
    }
    return shortlistReports.get(name);
}

// ---------- What we're looking for ----------
const BRIEF_KEY = "scouting-brief-v2";

// The needs the shortlisted players were found for, in the order they were added
function shortlistNeeds(list = getShortlist()) {
    return [...new Set(list.map(item => item.need).filter(Boolean))];
}

// {needs: [card keys], styles: [style keys], extra: "words"}. Until the scout changes it, the needs follow the shortlist.
function getBrief() {
    let saved = null;
    try { saved = JSON.parse(localStorage.getItem(BRIEF_KEY) || "null"); } catch (error) { saved = null; }
    const extra = typeof saved?.extra === "string" ? saved.extra : "";
    const needs = Array.isArray(saved?.needs) ? saved.needs.filter(key => NEEDS[key]) : shortlistNeeds();
    const styles = Array.isArray(saved?.styles) ? saved.styles : [];
    return {needs, styles, extra, chosen: Array.isArray(saved?.needs)};
}

function saveBrief(changes) {
    const current = getBrief();
    const next = {needs: current.chosen ? current.needs : null, styles: current.styles, extra: current.extra, ...changes};
    localStorage.setItem(BRIEF_KEY, JSON.stringify(next));
}

// "More goals: a finisher who turns chances into goals"
function needSentence(key) {
    const info = NEEDS[key];
    if (!info) return "";
    return info.hint ? `${info.name}: ${info.hint.charAt(0).toLowerCase()}${info.hint.slice(1)}` : info.name;
}

function refreshBrief() {
    const brief = getBrief();
    const options = Object.entries(NEEDS).map(([key, info]) => ({value: key, label: `${info.name} (${info.hint.toLowerCase()})`, short: info.name}));
    const dropdown = checkDropdown(options, new Set(brief.needs), "Pick the type of player", values => saveBrief({needs: values}));
    dropdown.id = "shortlist-brief-needs";
    document.getElementById("shortlist-brief-needs").replaceWith(dropdown);
    if (document.activeElement !== briefExtra) briefExtra.value = brief.extra;
    refreshBriefStyles();
}

// "Inside forward: cuts inside to shoot, dribble and set up goals", worded like needSentence
function styleSentence(style) {
    return `${style.label}: ${style.about.charAt(0).toLowerCase()}${style.about.slice(1).replace(/\.$/, "")}`;
}

async function refreshBriefStyles() {
    let styles = [];
    try { styles = await loadStyles(); } catch (error) { console.error(error); }
    const options = styles.map(style => ({value: style.key, label: styleSentence(style), short: style.label}));
    const emptyText = styles.length ? "Any playing style" : "Could not load the playing styles";
    const dropdown = checkDropdown(options, new Set(getBrief().styles), emptyText, values => saveBrief({styles: values}));
    dropdown.id = "shortlist-brief-styles";
    document.getElementById("shortlist-brief-styles").replaceWith(dropdown);
}

const briefExtra = document.getElementById("shortlist-brief-extra");
briefExtra.addEventListener("input", () => saveBrief({extra: briefExtra.value}));

// ---------- Each player's top skill ----------
function topPercent(percentile) {
    return Math.max(1, Math.round(100 - percentile));
}

// "Best at getting into the box: top 4% of strikers in Premier League. Also strong at setting up goals."
function topSkillLine(report) {
    const rated = [...report.ratings].filter(rating => rating.percentile !== null && rating.percentile !== undefined)
        .sort((a, b) => b.percentile - a.percentile);
    if (!rated.length) return "Not rated yet: too few minutes to compare.";
    const [best, next] = rated;
    if (best.percentile < 50) return `No standout skill yet. Closest is ${best.label.toLowerCase()} (${best.band.toLowerCase()}).`;
    let line = `Best at ${best.label.toLowerCase()}: top ${topPercent(best.percentile)}% of ${report.peers} in ${report.competition}.`;
    if (next && next.percentile >= 75) line += ` Also strong at ${next.label.toLowerCase()}.`;
    return line;
}

function renderTopSkills(reports) {
    const box = document.getElementById("shortlist-top-skills");
    const list = el("ul", "top-skill-list");
    const saved = getShortlist();
    reports.forEach(report => {
        const item = el("li", "top-skill");
        const need = needName(saved.find(entry => entry.name === report.name)?.need);
        item.append(el("strong", null, report.name), el("span", "top-skill-club", ` · ${report.team}${need ? ` · found for ${need.toLowerCase()}` : ""}`), el("p", null, topSkillLine(report)));
        list.append(item);
    });
    box.replaceChildren(el("p", "eyebrow", "Each player's top skill"), list);
    box.hidden = false;
}

function dotsCell(rating) {
    const cell = el("td");
    if (!rating) {
        cell.append(el("span", "compare-missing", "Not rated for this position"));
        return cell;
    }
    cell.append(ratingDots(rating));
    return cell;
}

// The best of two weak players is still weak, so only an average or better rating (50+) can lead a skill
const LEADER_MINIMUM = 50;

// Rows are the skills in the order the first report lists them, then any others
function skillRows(reports) {
    const labels = [];
    reports.forEach(report => report.ratings.forEach(rating => {
        if (!labels.includes(rating.label)) labels.push(rating.label);
    }));
    return labels.map(label => {
        const ratings = reports.map(report => report.ratings.find(rating => rating.label === label) || null);
        const scores = ratings.map(rating => rating?.percentile ?? -1);
        const best = Math.max(...scores);
        return {label, ratings, leader: best >= LEADER_MINIMUM && scores.filter(score => score === best).length === 1 ? scores.indexOf(best) : -1};
    });
}

function verdict(reports, rows) {
    const wins = reports.map(() => []);
    rows.forEach(row => { if (row.leader >= 0) wins[row.leader].push(row.label.toLowerCase()); });
    return reports
        .map((report, index) => wins[index].length
            ? `${report.name} leads on ${joinWords(wins[index].slice(0, 3))}.`
            : `${report.name} has no clear lead on any skill here.`)
        .join(" ");
}

function joinWords(words) {
    return words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`;
}

async function renderShortlist() {
    const list = getShortlist();
    renderShortlistItems(list);

    const table = document.getElementById("compare-table");
    const verdictBox = document.getElementById("compare-verdict");
    const topSkills = document.getElementById("shortlist-top-skills");
    document.getElementById("compare-swipe")?.remove();
    verdictBox.hidden = true;
    topSkills.hidden = true;

    refreshBrief();

    if (list.length < 2) {
        table.replaceChildren(el("p", "home-message", "Add at least two players to compare them side by side."));
        return;
    }

    table.replaceChildren(el("p", "home-message", "Comparing players..."));
    const chosen = list.slice(0, MAX_COMPARE);

    try {
        const allReports = await Promise.all(list.map(item => fetchShortlistReport(item.name)));
        renderTopSkills(allReports);
        const reports = allReports.slice(0, chosen.length);
        const rows = skillRows(reports);

        const grid = el("table", "compare-table");
        const head = el("tr");
        head.append(el("th", null, "What matters"));
        reports.forEach(report => {
            const th = el("th");
            th.scope = "col";
            const facts = report.facts[0] || `${report.games ?? "?"} games`;
            th.append(el("span", "compare-player", report.name), el("span", "compare-sub", `${report.team} · ${report.competition}`), el("span", "compare-sub", facts));
            head.append(th);
        });
        const thead = el("thead");
        thead.append(head);

        const body = el("tbody");
        rows.forEach(row => {
            const tr = el("tr");
            const label = el("th", null, row.label);
            label.scope = "row";
            tr.append(label);
            row.ratings.forEach((rating, index) => {
                const cell = dotsCell(rating);
                if (index === row.leader) cell.append(el("span", "best-pill", "Best"));
                tr.append(cell);
            });
            body.append(tr);
        });
        grid.append(thead, body);
        table.replaceChildren(grid);
        if (reports.length > 1) table.before(Object.assign(el("p", "swipe-hint", "Swipe the table sideways to see every player."), {id: "compare-swipe"}));

        if (list.length > MAX_COMPARE) table.append(el("p", "shortlist-help", `Showing the first ${MAX_COMPARE} players on your shortlist.`));

        verdictBox.replaceChildren(el("p", "eyebrow", "Quick verdict"), el("p", null, verdict(reports, rows)));
        verdictBox.hidden = false;
    } catch (error) {
        table.replaceChildren(el("p", "home-message", error.message));
        console.error(error);
    }
}

updateShortlistCount();
