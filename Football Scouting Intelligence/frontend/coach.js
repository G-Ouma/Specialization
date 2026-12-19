// Coach report: the scout picks what to print, and the page prints a clean report instead of the screen.
// Relies on el() from script.js and the shortlist helpers in shortlist.js
// (getShortlist, getBrief, fetchShortlistReport, topSkillLine, skillRows, verdict).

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
    document.getElementById("coach-brief").value = getBrief();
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
        brief: document.getElementById("coach-brief").value.trim(),
        names: coachPlayerBoxes().filter(box => box.checked).map(box => box.value),
        sections,
        paper,
    };
}

// ---------- The printed report ----------
function coachDots(rating) {
    if (!rating) return el("span", "cr-missing", "Not rated");
    const wrap = el("span", "cr-dots");
    wrap.setAttribute("aria-label", `${rating.dots} out of 10`);
    wrap.append(el("span", "cr-on", "●".repeat(rating.dots)), el("span", "cr-off", "○".repeat(10 - rating.dots)));
    return wrap;
}

function coachSection(title) {
    const section = el("section", "cr-section");
    section.append(el("h2", null, title));
    return section;
}

function coachSummary(reports, notes, withNotes) {
    const section = coachSection("Who should we sign?");
    reports.forEach(report => {
        const block = el("div", "cr-pick");
        block.append(
            el("h3", null, report.name),
            el("p", "cr-sub", [report.position, report.team, report.competition, report.season].filter(Boolean).join(" · ")),
            el("p", "cr-top-skill", topSkillLine(report)),
        );
        if (report.facts.length) block.append(el("p", "cr-fact", report.facts.slice(0, 2).join(". ") + "."));
        if (withNotes && notes[report.name]) block.append(el("p", "cr-note", `Scout's note: ${notes[report.name]}`));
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
    section.append(el("p", "cr-help", "Each dot means beating 1 in 10 players in the same position in their own league. 10 dots is the best. ★ marks the best player for that skill."));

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

function coachPlayerPage(report, note, withNotes) {
    const page = el("section", "cr-player");
    page.append(
        el("h2", null, report.name),
        el("p", "cr-sub", [report.position, report.team, report.competition, report.season, report.nationality].filter(Boolean).join(" · ")),
        el("p", "cr-summary", report.summary),
    );
    if (report.facts.length) {
        const facts = el("ul", "cr-facts");
        report.facts.forEach(fact => facts.append(el("li", null, fact)));
        page.append(facts);
    }

    const columns = el("div", "cr-columns");
    columns.append(coachList("Strengths", report.strengths, "cr-good"), coachList("Watch-outs", report.watch_outs, "cr-warn"));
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

    if (withNotes && note) page.append(el("p", "cr-note", `Scout's note: ${note}`));
    return page;
}

function buildCoachReport(choices, reports) {
    const notes = Object.fromEntries(getShortlist().map(item => [item.name, item.note || ""]));
    const withNotes = choices.sections.has("notes");
    const report = document.getElementById("coach-report");

    const header = el("div", "cr-header");
    header.append(
        el("h1", null, choices.title),
        el("p", "cr-meta", `${coachToday()} · ${reports.length} player${reports.length === 1 ? "" : "s"} · Football Scouting Intelligence`),
    );
    const parts = [header];

    if (choices.brief) {
        const brief = el("div", "cr-brief");
        brief.append(el("p", "cr-label", "What we're looking for"), el("p", null, choices.brief));
        parts.push(brief);
    }
    if (choices.sections.has("summary")) parts.push(coachSummary(reports, notes, withNotes));
    if (choices.sections.has("compare") && reports.length > 1) parts.push(coachComparison(reports));
    if (choices.sections.has("players")) reports.forEach(item => parts.push(coachPlayerPage(item, notes[item.name], withNotes)));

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
    if (!choices.sections.size || (choices.sections.size === 1 && choices.sections.has("notes"))) {
        return coachShowError("Tick at least one part of the report to print.");
    }
    coachShowError("");

    const go = document.getElementById("coach-go");
    go.disabled = true;
    go.textContent = "Preparing...";
    try {
        const reports = await Promise.all(choices.names.map(name => fetchShortlistReport(name)));
        localStorage.setItem(COACH_TITLE_KEY, choices.title);
        localStorage.setItem(BRIEF_KEY, choices.brief);
        briefInput.value = choices.brief;

        buildCoachReport(choices, reports);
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
