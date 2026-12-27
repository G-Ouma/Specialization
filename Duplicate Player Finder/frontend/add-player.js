import { el, fillUsers, playerCard, recordText, request, sentence, showDate, showResult } from "./common.js";

const form = document.getElementById("player-form");
const result = document.getElementById("result");
const formError = document.getElementById("form-error");
const userList = document.getElementById("user");

function readForm() {
    const value = (name) => form.elements[name].value.trim() || null;
    const number = (name) => (value(name) === null ? null : Number(value(name)));
    return {
        name: value("name") ?? "", date_of_birth: value("date_of_birth"), team_id: number("team_id"),
        position: value("position"), shirt_number: number("shirt_number"),
    };
}

function showError(message) {
    formError.textContent = message;
    formError.hidden = !message;
}

const show = (...content) => showResult(result, ...content);

// The step before saving: show everyone who looks the same

function showLookalikes(details, lookalikes) {
    const likely = lookalikes.filter((item) => item.level === "likely the same");
    const reasons = new Map();
    const saveError = el("p", { class: "error", role: "alert", hidden: true });
    const add = el("button", { type: "button", class: "primary", text: "Add as a new player" });
    const hint = el("p", { class: "hint" });

    const update = () => {
        const waiting = likely.filter((item) => (reasons.get(item.player.id) ?? "").trim().length < 3).length;
        add.disabled = waiting > 0;
        hint.textContent = waiting ? "To add a new player, first say why each likely match is a different person." : "";
    };
    add.addEventListener("click", async () => {
        add.disabled = true;
        const different_from = [...reasons].filter(([, reason]) => reason.trim().length >= 3).map(([player_id, reason]) => ({ player_id, reason }));
        const problem = await save(details, different_from);
        saveError.textContent = problem ?? "";
        saveError.hidden = !problem;
        if (problem) update();
    });
    update();

    show(
        el("h2", { text: likely.length ? "This player may already be here" : "Is it one of these players?" }),
        el("p", { class: "intro", text: "Nothing has been saved yet." }),
        ...lookalikes.map((item) => lookalikeCard(details, item, (reason) => { reasons.set(item.player.id, reason); update(); })),
        el("div", { class: "decide" }, hint, saveError, add),
    );
}

function lookalikeCard(details, { player, level, reasons }, onReason) {
    const isLikely = level === "likely the same";
    const reasonBox = el("input", { type: "text", maxlength: 500, placeholder: "For example: brothers", on: { input: (event) => onReason(event.target.value) } });
    const reasonField = el("label", { class: "reason", hidden: true }, "Why is this a different person?", reasonBox);
    const different = el("button", {
        type: "button", class: "quiet", "aria-expanded": "false", text: "Different person",
        on: {
            click: () => {
                reasonField.hidden = !reasonField.hidden;
                different.setAttribute("aria-expanded", String(!reasonField.hidden));
                if (reasonField.hidden) reasonBox.value = "";
                else reasonBox.focus();
                onReason(reasonBox.value);
            },
        },
    });
    return el("article", { class: `card lookalike ${isLikely ? "likely" : "possible"}` },
        el("div", { class: "card-top" },
            el("h3", { text: player.name }),
            el("span", { class: "level", text: isLikely ? "Likely the same" : "Possibly the same" }),
        ),
        el("p", { class: "why", text: sentence(reasons) }),
        comparisonTable(details, player),
        el("p", { class: "record", text: recordText(player.totals) }),
        el("div", { class: "actions" },
            el("button", { type: "button", class: "secondary", text: "Same person", on: { click: () => showExisting(player) } }),
            different,
        ),
        reasonField,
    );
}

function comparisonTable(details, player) {
    const club = details.team_id && form.elements.team_id.querySelector(`option[value="${details.team_id}"]`).textContent;
    const rows = [
        ["Name", details.name, player.name], ["Born", showDate(details.date_of_birth), showDate(player.date_of_birth)], ["Club", club, player.team],
        ["Position", details.position, player.position], ["Shirt", details.shirt_number, player.shirt_number],
    ];
    return el("table", {},
        el("thead", {}, el("tr", {}, el("td"), el("th", { scope: "col", text: "You typed" }), el("th", { scope: "col", text: "Already here" }))),
        el("tbody", {}, ...rows.map(([label, typed, existing]) =>
            el("tr", { class: typed && typed === existing ? "same" : undefined },
                el("th", { scope: "row", text: label }),
                el("td", { text: typed ?? "Not given", class: typed ? undefined : "missing" }),
                el("td", { text: existing ?? "Not given", class: existing ? undefined : "missing" }),
            ))),
    );
}

// The two endings: use the player who is already here, or save a new one

function showExisting(player) {
    form.reset();
    show(
        el("h2", { text: `Use ${player.name}'s record` }),
        el("p", { class: "intro", text: "Nothing new was added, so all their matches stay together." }),
        playerCard(player),
    );
}

// Returns a message if it could not be saved
async function save(details, different_from) {
    try {
        const { status, data } = await request("players", { ...details, user: userList.value, different_from });
        if (status === 409) {
            showLookalikes(details, data.lookalikes);
            return null;
        }
        form.reset();
        show(el("h2", { text: `${data.name} was added` }), el("p", { class: "intro", text: "The form is ready for the next player." }), playerCard(data));
        return null;
    } catch (error) {
        return error.message;
    }
}

// Changing the form makes the matches on the page out of date
form.addEventListener("input", () => { result.replaceChildren(); showError(""); });

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    showError("");
    const invalid = [...form.elements].find((field) => !field.checkValidity());
    if (invalid) {
        showError(invalid.name === "name" ? "Type the player's name." : `Check this field: ${invalid.validationMessage}`);
        invalid.focus();
        return;
    }
    const button = form.querySelector("button");
    const details = readForm();
    button.disabled = true;
    try {
        const { data } = await request("players/check", details);
        if (data.lookalikes.length) showLookalikes(details, data.lookalikes);
        else showError((await save(details, [])) ?? "");
    } catch (error) {
        showError(error.message);
    } finally {
        button.disabled = false;
    }
});

try {
    const { data } = await request("options");
    form.elements.team_id.append(...data.teams.map((team) => el("option", { value: team.id, text: team.name })));
    form.elements.position.append(...data.positions.map((position) => el("option", { value: position, text: position })));
    fillUsers(userList, data);
} catch (error) {
    showError(error.message);
}
