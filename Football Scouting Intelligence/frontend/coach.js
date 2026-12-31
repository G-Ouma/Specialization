// Coach report: the scout picks what to print, and the page prints a clean report instead of the screen.
// Relies on el() and loadStyles() from script.js and the shortlist helpers in shortlist.js
// (getShortlist, getBrief, needName, needSentence, chosenWatchOuts, fetchShortlistReport, topSkillLine, skillRows, styleSentence, verdict).

const COACH_MAX_PLAYERS = 6;
const COACH_TITLE_KEY = "scouting-coach-title";

const coachDialog = document.getElementById("coach-dialog");
const coachForm = document.getElementById("coach-form");
const coachError = document.getElementById("coach-error");

function coachToday() {
    return new Date().toLocaleDateString(undefined, {day: "numeric", month: "long", year: "numeric"});
}

function coachShowError(text) {
    coachError.textContent = text;
    coachError.hidden = !text;
}

// ---------- The options dialog ----------
function coachPlayerBoxes() {
    return [...document.querySelectorAll("#coach-players input[type=checkbox]")];
}

// Stop at the most players that fit side by side on one sheet
function coachLimitPlayers() {
    const boxes = coachPlayerBoxes();
    const full = boxes.filter(box => box.checked).length >= COACH_MAX_PLAYERS;
    boxes.forEach(box => { box.disabled = full && !box.checked; });
}

function openCoachDialog() {
    document.body.classList.remove("coach-printing");
    const list = getShortlist();
    coachShowError("");

    document.getElementById("coach-title").value = localStorage.getItem(COACH_TITLE_KEY) || "Signing report";
    // Notes are an optional extra: ticked only when the scout has written some
    document.getElementById("coach-notes").checked = list.some(item => (item.note || "").trim());
    document.getElementById("coach-player-limit").textContent = list.length > COACH_MAX_PLAYERS ? `(up to ${COACH_MAX_PLAYERS})` : "";

    const players = document.getElementById("coach-players");
    if (!list.length) {
        players.replaceChildren(el("p", "shortlist-help", "Your shortlist is empty. Add players first."));
    } else {
        players.replaceChildren(...list.map((item, index) => {
            const label = el("label");
            const box = el("input");
            box.type = "checkbox";
            box.value = item.name;
            box.checked = index < 4;
            box.addEventListener("change", coachLimitPlayers);
            const text = el("span", null, item.name);
            if (item.team) text.append(el("span", "coach-option-sub", ` · ${item.team}`));
            label.append(box, text);
            return label;
        }));
        coachLimitPlayers();
    }
    coachDialog.showModal();
}

function coachChoices() {
    const sections = new Set([...coachForm.querySelectorAll("input[name=coach-section]:checked")].map(box => box.value));
    const paper = coachForm.querySelector("input[name=coach-paper]:checked")?.value || "auto";
    return {
        title: document.getElementById("coach-title").value.trim() || "Signing report",
        brief: getBrief(),
        names: coachPlayerBoxes().filter(box => box.checked).map(box => box.value),
        sections,
        paper,
    };
}

// ---------- The printed report ----------
const SVG_NS = "http://www.w3.org/2000/svg";

// Drawn as shapes, not letters or boxes: on paper every circle is then exactly round and
// the blank ones are the same size as the filled ones
function coachDots(rating) {
    if (!rating) return el("span", "cr-missing", "Not rated");
    const drawing = document.createElementNS(SVG_NS, "svg");
    drawing.setAttribute("class", `cr-dots score-${rating.dots}`);
    drawing.setAttribute("viewBox", "0 -1 118 12");
    drawing.setAttribute("role", "img");
    drawing.setAttribute("aria-label", `${rating.dots} out of 10`);
    for (let i = 0; i < 10; i++) {
        const filled = i < rating.dots;
        const circle = document.createElementNS(SVG_NS, "circle");
        circle.setAttribute("class", filled ? "cr-on" : "cr-off");
        circle.setAttribute("cx", 5 + i * 12);
        circle.setAttribute("cy", 5);
        circle.setAttribute("r", filled ? 5 : 4.4);  // the blank ring's 1.2 line brings it out to 5
        drawing.append(circle);
    }
    return drawing;
}

function coachSection(title) {
    const section = el("section", "cr-section");
    section.append(el("h2", null, title));
    return section;
}

function coachSummary(reports, saved, choices) {
    const section = coachSection("Who should we sign?");
    reports.forEach(report => {
        const item = saved[report.name];
        const block = el("div", "cr-pick");
        const title = el("h3", null, report.name);
        // With a style in the brief, the coach can see who plays it
        const style = choices.styles.length ? report.style?.label : null;
        const need = needName(item?.need);
        if (need) title.append(el("span", "cr-need", `Found for: ${need}`));
        block.append(
            title,
            el("p", "cr-sub", [report.position, style, report.team, report.competition, report.season].filter(Boolean).join(" · ")),
            el("p", "cr-top-skill", topSkillLine(report)),
        );
        if (report.facts.length) block.append(el("p", "cr-fact", report.facts.slice(0, 2).join(". ") + "."));
        if (choices.sections.has("watch")) {
            const watch = chosenWatchOuts(item, report);
            if (watch.length) block.append(el("p", "cr-watch", `Watch out: ${watch.map(line => line.replace(/\.$/, "")).join("; ")}.`));
        }
        if (choices.sections.has("notes") && item?.note) block.append(el("p", "cr-note", `Scout's note: ${item.note}`));
        section.append(block);
    });
    if (reports.length > 1) {
        const box = el("div", "cr-verdict");
        box.append(el("strong", null, "Quick verdict: "), verdict(reports, skillRows(reports)));
        section.append(box);
    }
    return section;
}

function coachComparison(reports) {
    const section = coachSection("Side by side");
    section.classList.add("cr-compare");
    section.append(el("p", "cr-help", "Each dot means beating 1 in 10 players in the same position in their own league. 10 dots is the best. Red is weak, grey is average and green is strong. ★ marks the best player for that skill, if they are at least average."));

    const table = el("table", "cr-table");
    const head = el("tr");
    head.append(el("th", null, "What matters"));
    reports.forEach(report => {
        const th = el("th");
        th.append(el("span", "cr-th-name", report.name), el("span", "cr-th-sub", report.team));
        head.append(th);
    });
    const thead = el("thead");
    thead.append(head);

    const body = el("tbody");
    skillRows(reports).forEach(row => {
        const tr = el("tr");
        tr.append(el("th", null, row.label));
        row.ratings.forEach((rating, index) => {
            const cell = el("td", index === row.leader ? "cr-best" : null);
            cell.append(coachDots(rating));
            if (index === row.leader) cell.append(el("span", "cr-star", " ★"));
            tr.append(cell);
        });
        body.append(tr);
    });
    table.append(thead, body);
    section.append(table);
    return section;
}

function coachList(title, items, className) {
    const box = el("div", `cr-list ${className}`);
    box.append(el("h3", null, title));
    const list = el("ul");
    (items.length ? items : ["Nothing stands out."]).forEach(item => list.append(el("li", null, item)));
    box.append(list);
    return box;
}

function coachPlayerPage(report, item, choices) {
    const page = el("section", "cr-player");
    page.append(
        el("h2", null, report.name),
        el("p", "cr-sub", [report.position, report.team, report.competition, report.season, report.nationality].filter(Boolean).join(" · ")),
    );
    const need = needName(item?.need);
    if (need) page.append(el("p", "cr-need-line", `Found for: ${needSentence(item.need)}`));
    page.append(el("p", "cr-summary", report.summary));
    if (report.facts.length) {
        const facts = el("ul", "cr-facts");
        report.facts.forEach(fact => facts.append(el("li", null, fact)));
        page.append(facts);
    }

    const columns = el("div", "cr-columns");
    columns.append(coachList("Strengths", report.strengths, "cr-good"));
    if (choices.sections.has("watch")) columns.append(coachList("Watch-outs", chosenWatchOuts(item, report), "cr-warn"));
    page.append(columns);

    const skills = el("table", "cr-table cr-skills");
    const body = el("tbody");
    report.ratings.forEach(rating => {
        const tr = el("tr");
        const dots = el("td");
        dots.append(coachDots(rating));
        tr.append(el("th", null, rating.label), dots, el("td", "cr-band", rating.band));
        body.append(tr);
    });
    skills.append(body);
    page.append(el("h3", null, `Skills against ${report.peer_count ?? ""} ${report.peers} in ${report.competition}`.replace("  ", " ")), skills);

    if (choices.sections.has("notes") && item?.note) page.append(el("p", "cr-note", `Scout's note: ${item.note}`));
    return page;
}

// ---------- The written verdict ----------
// Only offered when the assistant is switched on
fetch(`${API_URL}/ai/status`)
    .then(response => response.ok ? response.json() : {enabled: false})
    .then(status => { document.getElementById("coach-ai-option").hidden = !status.enabled; })
    .catch(() => {});

async function fetchCoachVerdict(choices) {
    const {needs, styles, extra} = choices.brief;
    const response = await fetch(`${API_URL}/ai/verdict`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({players: choices.names, needs, styles, extra: extra.trim()}),
        signal: AbortSignal.timeout(45000),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The verdict could not be written this time.");
    return data.verdict;
}

function coachWrittenVerdict(text) {
    const section = coachSection("Our verdict");
    section.append(el("p", "cr-written", text));
    return section;
}

function buildCoachReport(choices, reports, writtenVerdict) {
    const saved = Object.fromEntries(getShortlist().map(item => [item.name, item]));
    const notes = Object.fromEntries(Object.values(saved).map(item => [item.name, (item.note || "").trim()]));
    const withNotes = choices.sections.has("notes");
    const report = document.getElementById("coach-report");

    const header = el("div", "cr-header");
    header.append(
        el("h1", null, choices.title),
        el("p", "cr-meta", `${coachToday()} · ${reports.length} player${reports.length === 1 ? "" : "s"} · Football Scouting Intelligence`),
    );
    const parts = [header];

    const {needs, extra} = choices.brief;
    if (choices.sections.has("brief") && (needs.length || choices.styles.length || extra.trim())) {
        const brief = el("div", "cr-brief");
        brief.append(el("p", "cr-label", "What we're looking for"));
        if (needs.length || choices.styles.length) {
            const list = el("ul", "cr-brief-needs");
            needs.forEach(key => list.append(el("li", null, needSentence(key))));
            choices.styles.forEach(style => list.append(el("li", null, styleSentence(style))));
            brief.append(list);
        }
        if (extra.trim()) brief.append(el("p", null, extra.trim()));
        parts.push(brief);
    }
    if (writtenVerdict) parts.push(coachWrittenVerdict(writtenVerdict));
    if (choices.sections.has("summary")) parts.push(coachSummary(reports, saved, choices));
    if (choices.sections.has("compare") && reports.length > 1) parts.push(coachComparison(reports));
    if (choices.sections.has("players")) reports.forEach(report => parts.push(coachPlayerPage(report, saved[report.name], choices)));

    // Notes on their own when there is no other place for them
    if (withNotes && !choices.sections.has("summary") && !choices.sections.has("players")) {
        const written = reports.filter(item => notes[item.name]);
        if (written.length) {
            const section = coachSection("Scout's notes");
            const list = el("ul", "cr-facts");
            written.forEach(item => {
                const line = el("li");
                line.append(el("strong", null, `${item.name}: `), notes[item.name]);
                list.append(line);
            });
            section.append(list);
            parts.push(section);
        }
    }

    parts.push(el("p", "cr-footer", "Ratings compare each player with players in the same position in their own league and season."));
    report.replaceChildren(...parts);
}

function coachPaper(choices, count) {
    if (choices.paper !== "auto") return choices.paper;
    return choices.sections.has("compare") && count > 4 ? "landscape" : "portrait";
}

coachForm.addEventListener("submit", async event => {
    event.preventDefault();
    const choices = coachChoices();
    if (!choices.names.length) return coachShowError("Tick at least one player.");
    if (!["summary", "verdict", "compare", "players"].some(part => choices.sections.has(part))) {
        return coachShowError("Tick at least one part of the report to print.");
    }
    coachShowError("");

    const go = document.getElementById("coach-go");
    go.disabled = true;
    go.textContent = "Preparing...";
    try {
        // The styles in the brief, with their names; the list is only needed when one is picked
        const wanted = choices.brief.styles;
        choices.styles = wanted.length ? (await loadStyles()).filter(style => wanted.includes(style.key)) : [];
        const reports = await Promise.all(choices.names.map(name => fetchShortlistReport(name)));
        localStorage.setItem(COACH_TITLE_KEY, choices.title);

        let writtenVerdict = null;
        if (choices.sections.has("verdict")) {
            go.textContent = "Writing the verdict...";
            try {
                writtenVerdict = await fetchCoachVerdict(choices);
            } catch (error) {
                console.warn(error);
                coachForm.querySelector("input[value=verdict]").checked = false;
                const reason = error.name === "TimeoutError" ? "The verdict took too long." : error.message;
                coachShowError(`${reason} I've unticked it, so press Print to print without it.`);
                return;
            }
        }
        buildCoachReport(choices, reports, writtenVerdict);
        document.getElementById("coach-page-style").textContent =
            `@page { size: A4 ${coachPaper(choices, reports.length)}; margin: 14mm; }`;
        coachDialog.close();
        document.body.classList.add("coach-printing");
        window.print();
    } catch (error) {
        coachShowError(error.message);
        console.error(error);
    } finally {
        go.disabled = false;
        go.textContent = "Print";
    }
});

// Back to normal printing (Ctrl+P prints the screen) once the print window closes
window.addEventListener("afterprint", () => document.body.classList.remove("coach-printing"));

document.getElementById("coach-cancel").addEventListener("click", () => coachDialog.close());
document.getElementById("shortlist-print").addEventListener("click", openCoachDialog);
