// Scout table: every player, filtered, sorted, paged and exportable as CSV.
// Relies on el() and leagueFilter() from script.js.

const TABLE_PAGE_SIZE = 25;

const TABLE_PRESETS = {
    attacking: ["matches", "minutes", "goals", "goals_per_90", "shots_per_90", "box_touches_per_90", "aerial_duels_success_rate"],
    creating: ["matches", "minutes", "assists", "assists_per_90", "chances_created_per_90", "dribbles_per_90", "crosses_complete_per_90"],
    passing: ["matches", "minutes", "pass_accuracy", "passes_complete_per_90", "progressive_passes_complete_per_90", "chances_created_per_90"],
    defending: ["matches", "minutes", "tackles_won_per_90", "tackle_success_rate", "interceptions_per_90", "ball_won_opponent_per_90", "clearances_per_90", "blocks_per_90", "aerial_duels_success_rate"],
    goalkeeping: ["matches", "minutes", "saves", "goals_conceded", "goals_prevented_per_90", "save_percentage", "high_balls_per_90", "sweeper_actions_per_90"],
    discipline: ["matches", "minutes", "yellow_cards", "red_cards"],
};

const TABLE_LEVELS = [["10", "top 10%"], ["25", "top 25%"], ["50", "in the top half"]];

const tableState = {
    columns: TABLE_PRESETS.attacking.slice(),
    sort: "goals",
    order: "desc",
    offset: 0,
    conditions: [],
    meta: null,  // column list from the API, keyed by column key
    loaded: false,
};

let tableRequest = 0;
let tableController = null;

// ---------- Query ----------
function tableFilterParams() {
    const params = new URLSearchParams();
    const value = id => document.getElementById(id).value.trim();
    if (value("t-name")) params.set("name", value("t-name"));
    if (value("t-position")) params.set("position", value("t-position"));
    const {competition, season} = leagueFilter(value("t-league"));
    if (competition) params.set("competition", competition);
    if (season) params.set("season", season);
    const skip = leagueFilter(value("t-exclude")).competition;
    if (skip) params.set("exclude_competition", skip);
    if (value("t-nationality")) params.set("nationality", value("t-nationality"));
    if (value("t-style")) params.set("style", value("t-style"));
    params.set("minimum_minutes", value("t-minutes"));
    tableState.conditions.forEach(condition => params.append("top", `${condition.key}:${condition.level}`));
    params.set("sort", tableState.sort);
    params.set("order", tableState.order);
    return params;
}

async function loadTable() {
    const request = ++tableRequest;
    const params = tableFilterParams();
    params.set("limit", TABLE_PAGE_SIZE);
    params.set("offset", tableState.offset);
    document.getElementById("t-count").textContent = "Loading...";

    // A newer filter change replaces any request still on its way
    tableController?.abort();
    tableController = new AbortController();

    try {
        const response = await fetch(`${API_URL}/players/table?${params}`, {signal: tableController.signal});
        const data = await response.json();
        if (request !== tableRequest) return;
        if (!response.ok) throw new Error(data.detail || "Could not load the table.");

        if (!tableState.meta) {
            tableState.meta = Object.fromEntries(data.columns.map(column => [column.key, column]));
            renderColumnPicker();
        }
        renderTable(data);
    } catch (error) {
        if (request !== tableRequest || error.name === "AbortError") return;
        document.getElementById("t-count").textContent = "";
        document.getElementById("t-table").replaceChildren(tableMessageRow(error.message));
        console.error(error);
    }
}

function reloadFromStart() {
    tableState.offset = 0;
    loadTable();
}

// ---------- Drawing ----------
function tableMessageRow(text) {
    const body = el("tbody");
    const row = el("tr");
    const cell = el("td", "table-message", text);
    cell.colSpan = tableState.columns.length + 1;
    row.append(cell);
    body.append(row);
    return body;
}

function formatValue(key, value) {
    if (value === null || value === undefined) return "–";
    const unit = tableState.meta?.[key]?.unit || "";
    if (key === "minutes") return Math.round(value).toLocaleString();
    if (unit.startsWith("%")) return `${Math.round(value)}%`;
    return String(value);
}

function percentileTone(percentile) {
    if (percentile === null || percentile === undefined) return "";
    return percentile >= 75 ? "pct-hi" : percentile <= 25 ? "pct-lo" : "";
}

function rankText(percentile, row) {
    if (percentile === null || percentile === undefined) return "Not ranked: too few minutes or no data";
    const group = `${(row.position || "player").toLowerCase()}s in ${row.competition}`;
    return percentile >= 50
        ? `Top ${Math.max(1, Math.round(100 - percentile))}% of ${group}`
        : `Bottom ${Math.max(1, Math.round(percentile))}% of ${group}`;
}

function headerCell(key, label, unit) {
    const th = el("th");
    th.scope = "col";
    const button = el("button", "table-sort");
    button.type = "button";
    button.append(el("span", "table-head-label", label));
    if (unit) button.append(el("span", "table-head-unit", unit));
    if (tableState.sort === key) {
        th.setAttribute("aria-sort", tableState.order === "asc" ? "ascending" : "descending");
        button.append(el("span", "table-sort-arrow", tableState.order === "asc" ? "▲" : "▼"));
    }
    button.addEventListener("click", () => {
        if (tableState.sort === key) tableState.order = tableState.order === "asc" ? "desc" : "asc";
        else {
            tableState.sort = key;
            tableState.order = key === "name" ? "asc" : "desc";
        }
        reloadFromStart();
    });
    th.append(button);
    return th;
}

function renderTable(data) {
    const table = document.getElementById("t-table");

    const head = el("thead");
    const headRow = el("tr");
    headRow.append(headerCell("name", "Player", ""));
    tableState.columns.forEach(key => {
        const meta = tableState.meta[key];
        headRow.append(headerCell(key, meta.label, meta.unit));
    });
    head.append(headRow);

    if (!data.rows.length) {
        table.replaceChildren(head, tableMessageRow("Nobody matches these filters. Try fewer skill filters or fewer games played."));
    } else {
        const body = el("tbody");
        data.rows.forEach(row => {
            const tr = el("tr");
            const who = el("th");
            who.scope = "row";
            const link = el("a", "table-player", row.name);
            link.href = `#report/${encodeURIComponent(row.name)}`;
            who.append(link, el("span", "table-player-sub", [row.position, row.team, row.competition].filter(Boolean).join(" · ")));
            if (row.style) who.append(styleChip(row.style));
            tr.append(who);

            tableState.columns.forEach(key => {
                const percentile = row.percentiles[key];
                const td = el("td", percentileTone(percentile), formatValue(key, row.values[key]));
                if (tableState.meta[key].ranked) td.title = rankText(percentile, row);
                tr.append(td);
            });
            body.append(tr);
        });
        table.replaceChildren(head, body);
    }

    const from = data.total ? data.offset + 1 : 0;
    const to = Math.min(data.offset + data.limit, data.total);
    document.getElementById("t-count").textContent = `${data.total.toLocaleString()} players`;
    document.getElementById("t-page").textContent = data.total ? `${from}–${to} of ${data.total.toLocaleString()}` : "";
    document.getElementById("t-prev").disabled = data.offset === 0;
    document.getElementById("t-next").disabled = to >= data.total;
}

// ---------- Columns ----------
function renderColumnPicker() {
    const list = document.getElementById("t-column-list");
    list.replaceChildren(...Object.values(tableState.meta).map(column => {
        const label = el("label", "table-column-option");
        const box = el("input");
        box.type = "checkbox";
        box.value = column.key;
        box.checked = tableState.columns.includes(column.key);
        box.addEventListener("change", () => {
            const chosen = [...list.querySelectorAll("input:checked")].map(input => input.value);
            setColumns(chosen, null);
        });
        label.append(box, document.createTextNode(` ${column.label}${column.unit ? ` (${column.unit})` : ""}`));
        return label;
    }));
}

function setColumns(columns, preset) {
    tableState.columns = columns;
    document.querySelectorAll(".table-presets button").forEach(button => button.setAttribute("aria-pressed", String(button.dataset.preset === preset)));
    document.querySelectorAll("#t-column-list input").forEach(input => { input.checked = columns.includes(input.value); });

    // Keep the sort on a column that is still on screen
    if (tableState.sort !== "name" && !columns.includes(tableState.sort)) {
        tableState.sort = columns.find(key => tableState.meta?.[key]?.ranked) || "name";
        tableState.order = tableState.sort === "name" ? "asc" : "desc";
    }
    reloadFromStart();
}

document.querySelectorAll(".table-presets button").forEach(button => {
    button.addEventListener("click", () => {
        // Only keepers have goalkeeping numbers, so show keepers unless a position is already picked
        const position = document.getElementById("t-position");
        if (button.dataset.preset === "goalkeeping" && !position.value) {
            position.value = "Goalkeeper";
            showStyleOptions();
        }
        setColumns(TABLE_PRESETS[button.dataset.preset].slice(), button.dataset.preset);
    });
});

// ---------- Skill filters ("must be top 25% for scoring goals") ----------
function renderConditions() {
    const box = document.getElementById("t-conditions");
    const ranked = tableState.meta ? Object.values(tableState.meta).filter(column => column.ranked) : [];

    box.replaceChildren(...tableState.conditions.map((condition, index) => {
        const row = el("div", "table-condition");
        const skill = el("select");
        skill.setAttribute("aria-label", "Skill");
        ranked.forEach(column => skill.append(new Option(column.label, column.key)));
        skill.value = condition.key;
        skill.addEventListener("change", () => { condition.key = skill.value; reloadFromStart(); });

        const level = el("select");
        level.setAttribute("aria-label", "How good");
        TABLE_LEVELS.forEach(([value, text]) => level.append(new Option(text, value)));
        level.value = condition.level;
        level.addEventListener("change", () => { condition.level = level.value; reloadFromStart(); });

        const remove = el("button", "table-condition-remove", "×");
        remove.type = "button";
        remove.setAttribute("aria-label", "Remove this skill filter");
        remove.addEventListener("click", () => {
            tableState.conditions.splice(index, 1);
            renderConditions();
            reloadFromStart();
        });

        row.append(el("span", null, "Good at"), skill, level, remove);
        return row;
    }));
    document.getElementById("t-add-condition").hidden = tableState.conditions.length >= 3;
}

document.getElementById("t-add-condition").addEventListener("click", () => {
    const used = new Set(tableState.conditions.map(condition => condition.key));
    const next = tableState.columns.find(key => tableState.meta?.[key]?.ranked && !used.has(key)) || "goals_per_90";
    tableState.conditions.push({key: next, level: "25"});
    renderConditions();
    reloadFromStart();
});

// ---------- Playing style filter ----------
let tableStyles = [];

// Only styles that fit the chosen position; a style that no longer fits is cleared
function showStyleOptions() {
    const select = document.getElementById("t-style");
    const position = document.getElementById("t-position").value;
    const chosen = select.value;
    const fitting = tableStyles.filter(style => !position || style.positions.includes(position));
    select.replaceChildren(new Option("Any style", ""), ...fitting.map(style => new Option(style.label, style.key)));
    if (fitting.some(style => style.key === chosen)) select.value = chosen;
}

async function loadTableStyles() {
    try {
        tableStyles = await loadStyles();
        showStyleOptions();
    } catch (error) {
        console.error(error);
    }
}

// ---------- Filters, paging, export ----------
let tableTyping = null;
["t-name", "t-nationality"].forEach(id => document.getElementById(id).addEventListener("input", () => {
    clearTimeout(tableTyping);
    tableTyping = setTimeout(reloadFromStart, 300);
}));
document.getElementById("t-position").addEventListener("change", showStyleOptions);
["t-position", "t-style", "t-league", "t-exclude", "t-minutes"].forEach(id => document.getElementById(id).addEventListener("change", reloadFromStart));

document.getElementById("t-prev").addEventListener("click", () => {
    tableState.offset = Math.max(0, tableState.offset - TABLE_PAGE_SIZE);
    loadTable();
});
document.getElementById("t-next").addEventListener("click", () => {
    tableState.offset += TABLE_PAGE_SIZE;
    loadTable();
});

// Fetched first, so a refusal shows as a message instead of replacing the page
document.getElementById("t-csv").addEventListener("click", async event => {
    const button = event.currentTarget;
    const message = document.getElementById("t-csv-message");
    const params = tableFilterParams();
    tableState.columns.forEach(key => params.append("columns", key));
    button.disabled = true;
    message.textContent = "";
    try {
        const response = await fetch(`${API_URL}/players/table.csv?${params}`);
        if (!response.ok) throw new Error((await response.json()).detail || "Could not download the table.");
        const link = el("a");
        link.href = URL.createObjectURL(await response.blob());
        link.download = "players.csv";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    } catch (error) {
        message.textContent = error.message;
    } finally {
        button.disabled = false;
    }
});

// A short line on what the data covers
document.addEventListener("leagues-loaded", event => {
    const leagues = event.detail;
    const competitions = new Set(leagues.map(league => league.competition));
    const seasons = [...new Set(leagues.map(league => league.season))].sort();
    document.getElementById("t-data-note").textContent =
        `Every player we cover: ${competitions.size} competitions (${seasons.join(", ")}), from StatsBomb open data. Filter, sort by any column and download as a spreadsheet.`;
});

// Load the first page the first time the table is opened
function openScoutTable() {
    if (tableState.loaded) return;
    tableState.loaded = true;
    loadTableStyles();
    loadTable();
}
