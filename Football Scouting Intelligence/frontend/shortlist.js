// Shortlist and side-by-side compare. Saved in this browser until user accounts exist.
// Relies on el() from script.js and the scout report endpoint.

const SHORTLIST_KEY = "scouting-shortlist";
const MAX_COMPARE = 4;

function getShortlist() {
    try {
        const saved = JSON.parse(localStorage.getItem(SHORTLIST_KEY) || "[]");
        return Array.isArray(saved) ? saved.filter(item => item && typeof item.name === "string") : [];
    } catch (error) {
        return [];
    }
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
        : [...list, {name: player.name, team: player.team, competition: player.competition, note: ""}];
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

        const label = el("label", "shortlist-note-label", "Note");
        const note = el("input", "shortlist-note");
        note.type = "text";
        note.value = item.note || "";
        note.placeholder = "e.g. check fitness";
        note.addEventListener("change", () => {
            saveShortlist(getShortlist().map(saved => saved.name === item.name ? {...saved, note: note.value} : saved));
        });
        label.append(note);

        const remove = el("button", "link-button", "Remove");
        remove.type = "button";
        remove.setAttribute("aria-label", `Remove ${item.name} from the shortlist`);
        remove.addEventListener("click", () => {
            saveShortlist(getShortlist().filter(saved => saved.name !== item.name));
            renderShortlist();
        });

        box.append(link, el("p", "shortlist-club", [item.team, item.competition].filter(Boolean).join(" · ")), label, remove);
        return box;
    }));
}

function dotsCell(rating) {
    const cell = el("td");
    if (!rating) {
        cell.append(el("span", "compare-missing", "Not rated for this position"));
        return cell;
    }
    const dots = el("span", "dots");
    dots.setAttribute("role", "img");
    dots.setAttribute("aria-label", `${rating.dots} out of 10`);
    for (let i = 0; i < 10; i++) dots.append(el("span", i < rating.dots ? "dot dot-on" : "dot"));
    cell.append(dots);
    return cell;
}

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
        return {label, ratings, leader: best >= 0 && scores.filter(score => score === best).length === 1 ? scores.indexOf(best) : -1};
    });
}

function verdict(reports, rows) {
    const wins = reports.map(() => []);
    rows.forEach(row => { if (row.leader >= 0) wins[row.leader].push(row.label.toLowerCase()); });
    return reports
        .map((report, index) => wins[index].length
            ? `${report.name} leads on ${joinWords(wins[index].slice(0, 3))}.`
            : `${report.name} doesn't lead on any skill here.`)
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
    verdictBox.hidden = true;

    if (list.length < 2) {
        table.replaceChildren(el("p", "home-message", "Add at least two players to compare them side by side."));
        return;
    }

    table.replaceChildren(el("p", "home-message", "Comparing players..."));
    const chosen = list.slice(0, MAX_COMPARE);

    try {
        const reports = await Promise.all(chosen.map(async item => {
            const response = await fetch(`${API_URL}/players/${encodeURIComponent(item.name)}/report`);
            const data = await response.json();
            if (!response.ok) throw new Error(`${item.name}: ${data.detail || "could not load"}`);
            return data;
        }));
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

        if (list.length > MAX_COMPARE) table.append(el("p", "shortlist-help", `Showing the first ${MAX_COMPARE} players on your shortlist.`));

        verdictBox.replaceChildren(el("p", "eyebrow", "Quick verdict"), el("p", null, verdict(reports, rows)));
        verdictBox.hidden = false;
    } catch (error) {
        table.replaceChildren(el("p", "home-message", error.message));
        console.error(error);
    }
}

document.getElementById("shortlist-print").addEventListener("click", () => window.print());
updateShortlistCount();
