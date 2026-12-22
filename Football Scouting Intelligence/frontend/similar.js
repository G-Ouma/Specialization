// "Players like him" on the scout report: the closest styles from every league.
// Relies on el() and API_URL from script.js, shortlistButton() from shortlist.js and styleChip() from home.js.

let similarRequest = 0;
let similarLeagueList = null;

// Competition names, fetched once
function similarLeagues() {
    similarLeagueList ??= fetch(`${API_URL}/competitions`)
        .then(response => response.ok ? response.json() : [])
        .then(leagues => [...new Set(leagues.map(league => league.competition))])
        .catch(() => []);
    return similarLeagueList;
}

function similarSection(report) {
    const section = el("section", "report-section similar-section");
    const head = el("div", "similar-head");
    const title = el("div");
    title.append(
        el("h3", "report-heading", "Players with a similar style"),
        el("p", "report-note", `Closest matches from every league, on the skills that show how a player plays. Each player is ranked in their own league, so a match from a smaller league can be the cheaper option.`)
    );

    const filter = el("select", "similar-league");
    filter.setAttribute("aria-label", "Only show players from this league");
    filter.append(new Option("Any league", ""));
    similarLeagues().then(names => names.forEach(name => filter.append(new Option(`Only ${name}`, name))));

    // Only offered when the style model has placed this player
    const sameStyle = el("input");
    sameStyle.type = "checkbox";
    const controls = el("div", "similar-controls");
    controls.append(filter);
    if (report.style) {
        const label = el("label", "similar-same-style");
        label.append(sameStyle, el("span", "", `Same style only (${report.style.label})`));
        controls.append(label);
    }

    head.append(title, controls);
    const list = el("div", "similar-list");
    list.append(el("p", "home-message", "Finding similar players..."));
    section.append(head, list);

    const load = () => loadSimilar(report, list, filter.value, sameStyle.checked);
    filter.addEventListener("change", load);
    sameStyle.addEventListener("change", load);
    load();
    return section;
}

async function loadSimilar(report, list, league, sameStyle) {
    const request = ++similarRequest;
    const params = new URLSearchParams({limit: 6});
    if (league) params.set("competition", league);
    if (sameStyle) params.set("same_style", "true");

    try {
        const response = await fetch(`${API_URL}/players/${encodeURIComponent(report.name)}/similar?${params}`);
        const data = await response.json();
        if (request !== similarRequest) return;
        if (!response.ok) throw new Error(data.detail || "Could not find similar players.");

        if (!data.matches.length) {
            list.replaceChildren(el("p", "home-message", "No similar players with enough minutes for these choices."));
            return;
        }
        list.replaceChildren(...data.matches.map(match => similarCard(report, match)));
    } catch (error) {
        if (request !== similarRequest) return;
        list.replaceChildren(el("p", "home-message", error.message));
        console.error(error);
    }
}

function similarCard(report, match) {
    const card = el("article", "similar-card");

    const top = el("div", "similar-top");
    const who = el("div");
    who.append(
        el("h4", "similar-name", match.name),
        el("p", "similar-club", [match.position, match.team, match.competition].filter(Boolean).join(" · "))
    );
    const score = el("span", "similar-score", `${Math.round(match.similarity)}% match`);
    top.append(who, score);

    card.append(top);
    if (match.style) card.append(styleChip(match.style));
    card.append(el("p", "similar-record", match.record));
    if (match.reason) card.append(el("p", "similar-reason", match.reason));
    if (match.difference) card.append(el("p", "similar-difference", match.difference));

    const actions = el("div", "similar-actions");
    const readLink = el("a", "ghost-button", "Scout report");
    readLink.href = `#report/${encodeURIComponent(match.name)}`;
    const compareLink = el("a", "ghost-button", "Compare");
    compareLink.href = `#compare/${encodeURIComponent(report.name)}/${encodeURIComponent(match.name)}`;
    actions.append(readLink, compareLink, shortlistButton({name: match.name, team: match.team, competition: match.competition}));
    card.append(actions);
    return card;
}
