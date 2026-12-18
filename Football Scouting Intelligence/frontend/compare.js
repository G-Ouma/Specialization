// Head-to-head compare for team managers: two names in, plain words out.
// Relies on el() from script.js and getShortlist()/shortlistButton() from shortlist.js.

// Percentile points a player must lead by to "win" a skill; closer than this counts as level
const CLEAR_LEAD = 5;

const h2hInputs = [document.getElementById("h2h-one"), document.getElementById("h2h-two")];
let h2hShown = "";

// ---------- Name suggestions as you type ----------
let suggestTimer = null;
let suggestController = null;

async function loadSuggestions(text) {
    const list = document.getElementById("h2h-names");
    if (text.trim().length < 2) return;

    suggestController?.abort();
    suggestController = new AbortController();
    try {
        const response = await fetch(`${API_URL}/players/suggest?${new URLSearchParams({q: text, limit: 8})}`, {signal: suggestController.signal});
        if (!response.ok) return;
        const players = await response.json();
        list.replaceChildren(...players.map(player => {
            const option = el("option");
            option.value = player.name;
            option.label = [player.position, player.team, player.competition].filter(Boolean).join(" · ");
            return option;
        }));
    } catch (error) {
        if (error.name !== "AbortError") console.error(error);
    }
}

h2hInputs.forEach(input => input.addEventListener("input", () => {
    clearTimeout(suggestTimer);
    suggestTimer = setTimeout(() => loadSuggestions(input.value), 180);
}));

// ---------- Quick picks from the shortlist ----------
function renderPicks() {
    const box = document.getElementById("h2h-picks");
    const list = getShortlist();
    if (!list.length) {
        box.replaceChildren();
        return;
    }
    const chips = list.slice(0, 8).map(item => {
        const chip = el("button", "h2h-chip", item.name);
        chip.type = "button";
        chip.addEventListener("click", () => {
            const target = h2hInputs.find(input => !input.value.trim()) || h2hInputs[1];
            target.value = item.name;
            if (h2hInputs.every(input => input.value.trim())) submitCompare();
            else h2hInputs.find(input => !input.value.trim())?.focus();
        });
        return chip;
    });
    box.replaceChildren(el("span", "h2h-picks-label", "From your shortlist:"), ...chips);
}

// ---------- Route: #compare, #compare/<name> or #compare/<name>/<name> ----------
function submitCompare() {
    const [one, two] = h2hInputs.map(input => input.value.trim());
    if (!one || !two) {
        showCompareMessage("Type a name in both boxes to compare.");
        return;
    }
    location.hash = `compare/${encodeURIComponent(one)}/${encodeURIComponent(two)}`;
}

document.getElementById("h2h-form").addEventListener("submit", event => {
    event.preventDefault();
    submitCompare();
});

function showCompareMessage(text) {
    document.getElementById("h2h-result").replaceChildren(el("p", "home-message", text));
}

function openCompare(path) {
    renderPicks();
    const names = path.split("/").filter(Boolean).map(part => decodeURIComponent(part)).slice(0, 2);
    names.forEach((name, index) => { h2hInputs[index].value = name; });

    if (names.length < 2) {
        h2hShown = "";
        showCompareMessage(names.length
            ? `Now pick someone to compare with ${names[0]}.`
            : "Pick two players to see who is better at what.");
        h2hInputs[names.length].focus();
        return;
    }
    const key = names.join("|");
    if (key === h2hShown) return;
    h2hShown = key;
    runCompare(names);
}

async function fetchReport(name) {
    const response = await fetch(`${API_URL}/players/${encodeURIComponent(name)}/report`);
    const data = await response.json();
    if (!response.ok) throw new Error(response.status === 404 ? `We couldn't find "${name}". Try picking a name from the suggestions.` : (data.detail || "Could not load this player."));
    return data;
}

async function runCompare(names) {
    showCompareMessage("Comparing players...");
    try {
        const reports = await Promise.all(names.map(fetchReport));
        if (reports[0].name === reports[1].name) {
            showCompareMessage("That's the same player twice. Pick someone else for one of the boxes.");
            return;
        }
        renderHeadToHead(reports);
        document.title = `${reports[0].name} vs ${reports[1].name} · Compare`;
    } catch (error) {
        h2hShown = "";
        showCompareMessage(error.message);
        console.error(error);
    }
}

// ---------- Working out who wins each skill ----------
function headToHeadRows(a, b) {
    const labels = [];
    [a, b].forEach(report => report.ratings.forEach(rating => {
        if (!labels.includes(rating.label)) labels.push(rating.label);
    }));
    return labels.map(label => {
        const ratings = [a, b].map(report => report.ratings.find(rating => rating.label === label) || null);
        const [pa, pb] = ratings.map(rating => rating?.percentile ?? null);
        let winner = -1;
        if (pa !== null && pb !== null && Math.abs(pa - pb) >= CLEAR_LEAD) winner = pa > pb ? 0 : 1;
        return {label, ratings, winner};
    });
}

function joinList(words) {
    return words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`;
}

function skillWord(n) {
    return n === 1 ? "1 skill" : `${n} skills`;
}

function headToHeadVerdict(a, b, rows) {
    const wins = [[], []];
    rows.forEach(row => { if (row.winner >= 0) wins[row.winner].push(row.label.toLowerCase()); });
    const compared = rows.filter(row => row.ratings.every(Boolean)).length;
    const level = compared - wins[0].length - wins[1].length;

    let headline;
    if (wins[0].length === wins[1].length) headline = `Too close to call: each player wins ${skillWord(wins[0].length)}.`;
    else {
        const leader = wins[0].length > wins[1].length ? 0 : 1;
        const name = [a.name, b.name][leader];
        const gap = Math.abs(wins[0].length - wins[1].length);
        headline = gap >= 3
            ? `${name} comes out on top, winning ${wins[leader].length} of ${compared} skills.`
            : `${name} edges it, winning ${wins[leader].length} of ${compared} skills.`;
    }

    const details = [];
    if (wins[0].length) details.push(`${a.name} is better at ${joinList(wins[0].slice(0, 3))}.`);
    if (wins[1].length) details.push(`${b.name} is better at ${joinList(wins[1].slice(0, 3))}.`);
    if (level) details.push(`They are level on ${skillWord(level)}.`);
    return {headline, details: details.join(" "), score: [wins[0].length, wins[1].length]};
}

// ---------- Drawing the page ----------
function h2hPlayerCard(report, side) {
    const card = el("article", `h2h-card is-${side}`);
    card.append(
        el("p", "h2h-card-eyebrow", [report.position, report.season].filter(Boolean).join(" · ")),
        el("h3", "h2h-card-name", report.name),
        el("p", "h2h-card-club", [report.team, report.competition].filter(Boolean).join(" · "))
    );
    const facts = el("ul", "h2h-card-facts");
    report.facts.slice(0, 2).forEach(fact => facts.append(el("li", null, fact)));
    if (report.facts.length) card.append(facts);
    if (!report.qualified) card.append(el("p", "h2h-card-warning", `Only ${Math.round(report.minutes || 0)} minutes played, so treat these numbers with care.`));

    const actions = el("div", "h2h-card-actions");
    const link = el("a", "ghost-button", "Read scout report");
    link.href = `#report/${encodeURIComponent(report.name)}`;
    actions.append(link, shortlistButton({name: report.name, team: report.team, competition: report.competition}));
    card.append(actions);
    return card;
}

function sideCell(rating, side, won, lost) {
    const cell = el("div", `h2h-side is-${side}${won ? " is-winner" : ""}${lost ? " is-loser" : ""}`);
    if (!rating) {
        cell.append(el("span", "h2h-missing", "Not rated for this position"));
        return cell;
    }
    const track = el("div", "h2h-track");
    track.setAttribute("role", "img");
    track.setAttribute("aria-label", `${rating.band}`);
    const fill = el("span", "h2h-fill");
    fill.style.width = `${Math.max(rating.percentile ?? 0, 3)}%`;
    track.append(fill);
    cell.append(el("span", "h2h-band", rating.band), track);
    return cell;
}

function skillRow(row) {
    const line = el("div", "h2h-row");
    const label = el("div", "h2h-label");
    label.append(el("span", null, row.label));
    if (row.winner < 0 && row.ratings.every(Boolean)) label.append(el("span", "h2h-level", "Level"));
    line.append(
        sideCell(row.ratings[0], "a", row.winner === 0, row.winner === 1),
        label,
        sideCell(row.ratings[1], "b", row.winner === 1, row.winner === 0)
    );
    return line;
}

function fairnessNote(a, b) {
    if (a.peers === b.peers && a.competition === b.competition) {
        return `Both are measured against ${a.peers} in ${a.competition}.`;
    }
    const where = report => `${report.peers} in ${report.competition}`;
    return `${a.name} is measured against ${where(a)} and ${b.name} against ${where(b)}. Each bar shows how a player ranks in their own group, so this is a fair guide rather than a like-for-like test.`;
}

function renderHeadToHead([a, b]) {
    const rows = headToHeadRows(a, b);
    const result = headToHeadVerdict(a, b, rows);

    const header = el("div", "h2h-header");
    const score = el("div", "h2h-score");
    score.setAttribute("aria-label", `Skills won: ${a.name} ${result.score[0]}, ${b.name} ${result.score[1]}`);
    score.append(
        el("span", "h2h-score-number is-a", String(result.score[0])),
        el("span", "h2h-score-dash", "–"),
        el("span", "h2h-score-number is-b", String(result.score[1])),
        el("span", "h2h-score-caption", "skills won")
    );
    header.append(h2hPlayerCard(a, "a"), score, h2hPlayerCard(b, "b"));

    const verdict = el("div", "compare-verdict h2h-verdict");
    verdict.append(el("p", "eyebrow", "The verdict"), el("p", "h2h-verdict-headline", result.headline));
    if (result.details) verdict.append(el("p", null, result.details));

    const skills = el("section", "h2h-skills");
    const legend = el("div", "h2h-skills-head");
    legend.append(el("span", "is-a", a.name), el("h3", null, "Skill by skill"), el("span", "is-b", b.name));
    skills.append(legend, ...rows.map(skillRow), el("p", "report-note", `A longer bar means a higher rank. ${fairnessNote(a, b)}`));

    const swap = el("button", "ghost-button h2h-swap", "Swap sides");
    swap.type = "button";
    swap.addEventListener("click", () => {
        location.hash = `compare/${encodeURIComponent(b.name)}/${encodeURIComponent(a.name)}`;
    });

    document.getElementById("h2h-result").replaceChildren(header, verdict, skills, swap);
}
