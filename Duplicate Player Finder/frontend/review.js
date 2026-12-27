import { count, el, fillUsers, playerCard, recordText, request, sentence, showDate, showResult } from "./common.js";

const page = document.getElementById("page");
const userList = document.getElementById("user");
const DETAILS = [
    ["name", "Name", (player) => player.name], ["date_of_birth", "Born", (player) => showDate(player.date_of_birth)], ["team_id", "Club", (player) => player.team],
    ["position", "Position", (player) => player.position], ["shirt_number", "Shirt", (player) => player.shirt_number],
];
let reviewers = [];
let whenUserChanges = () => {};

function show(...content) {
    whenUserChanges = () => {};
    showResult(page, ...content);
}

function errorLine() {
    const line = el("p", { class: "error", role: "alert", hidden: true });
    line.show = (message) => { line.textContent = message ?? ""; line.hidden = !message; };
    return line;
}

// The list of suspected pairs

async function showPairs(message) {
    let pairs;
    try {
        ({ data: { pairs } } = await request("duplicates"));
    } catch (error) {
        show(el("h1", { text: "Review duplicates" }), el("p", { class: "error", role: "alert", text: error.message }));
        return;
    }
    const likely = pairs.filter((pair) => pair.level === "likely the same").length;
    show(
        el("h1", { text: "Review duplicates" }),
        message && el("p", { class: "done", role: "status", text: message }),
        el("p", { class: "intro", text: pairs.length
            ? `${count(pairs.length, "pair")} to look at. ${likely} ${likely === 1 ? "is" : "are"} likely the same person, and the others are possible.`
            : "No players look like the same person." }),
        el("ul", { class: "pairs" }, ...pairs.map(pairRow)),
    );
    window.scrollTo(0, 0);
}

function pairRow({ first, second, level, reasons }) {
    const isLikely = level === "likely the same";
    // Start with the record that has more matches as the one to keep
    const [keep, other] = second.totals.matches > first.totals.matches ? [second, first] : [first, second];
    return el("li", { class: `card lookalike ${isLikely ? "likely" : "possible"}` },
        el("div", { class: "pair-names" }, ...[keep, other].map((player) =>
            el("div", {}, el("h2", { text: player.name }), el("p", { class: "record", text: recordText(player.totals) })))),
        el("div", { class: "pair-why" }, el("span", { class: "level", text: isLikely ? "Likely the same" : "Possibly the same" }), el("p", { text: sentence(reasons) })),
        el("button", { type: "button", class: "secondary", "aria-label": `Review ${keep.name} and ${other.name}`, text: "Review", on: { click: () => showMerge(keep.id, other.id) } }),
    );
}

// One pair: compare, then merge or mark as different people

async function showMerge(keepId, mergeId) {
    let preview;
    try {
        ({ data: preview } = await request("merges/preview", { keep_id: keepId, merge_id: mergeId }));
    } catch (error) {
        // For example, somebody else has just merged one of them
        await showPairs();
        page.querySelector("h1").after(el("p", { class: "error", role: "alert", text: `${error.message}.` }));
        return;
    }
    const { kept, merged, shared, warnings, suggested_details } = preview;
    const taken = new Set(suggested_details);
    const minutes = new Map(shared.map((match) => [match.match_id, match.suggested_minutes]));
    const after = Object.fromEntries(["name", "date_of_birth", "team_id", "position", "shirt_number", "minutes"].map((name) => [name, el("td", { class: "after" })]));

    const mergeError = errorLine();
    const mergeButton = el("button", { type: "button", class: "primary", text: "Merge into one record" });
    const differentButton = el("button", { type: "button", class: "quiet", "aria-expanded": "false", text: "Different people" });
    const hint = el("p", { class: "hint" });
    let busy = false;

    const update = () => {
        for (const [name, , value] of DETAILS) {
            const text = value(taken.has(name) ? merged : kept);
            after[name].textContent = text ?? "Not given";
        }
        const lost = shared.reduce((sum, match) => sum + match.kept_minutes + match.merged_minutes, 0);
        const valid = shared.every((match) => { const played = minutes.get(match.match_id); return Number.isInteger(played) && played >= 0 && played <= match.length; });
        after.minutes.textContent = valid ? kept.totals.minutes + merged.totals.minutes - lost + [...minutes.values()].reduce((a, b) => a + b, 0) : "?";
        const isReviewer = reviewers.includes(userList.value);
        mergeButton.disabled = busy || !valid || !isReviewer;
        differentButton.disabled = busy || !isReviewer;
        hint.textContent = !isReviewer ? `Only a reviewer can decide. Choose ${reviewers.join(" or ")} at the top.` : valid ? "" : "Check the minutes: they can't be more than the match lasted.";
    };

    // Runs one decision at a time and shows the message if it fails
    const decide = async (errorBox, action) => {
        busy = true;
        update();
        errorBox.show();
        try {
            await action();
        } catch (error) {
            errorBox.show(error.message);
        } finally {
            busy = false;
            update();
        }
    };

    const chooseDetail = ([name, label, value]) => {
        const mine = value(kept), theirs = value(merged);
        const cell = (text, fromMerged) => {
            if (mine === theirs || !(mine && theirs)) return el("td", { text: text ?? "Not given", class: text ? undefined : "missing" });
            const radio = el("input", { type: "radio", name, checked: taken.has(name) === fromMerged, on: { change: () => { fromMerged ? taken.add(name) : taken.delete(name); update(); } } });
            return el("td", {}, el("label", { class: "choice" }, radio, el("span", { text })));
        };
        return el("tr", {}, el("th", { scope: "row", text: label }), cell(mine, false), cell(theirs, true), after[name]);
    };
    const total = (label, name, less = 0) => el("tr", {},
        el("th", { scope: "row", text: label }), el("td", { text: kept.totals[name] }), el("td", { text: merged.totals[name] }),
        name === "minutes" ? after.minutes : el("td", { class: "after", text: kept.totals[name] + merged.totals[name] - less }));

    mergeButton.addEventListener("click", () => decide(mergeError, async () => {
        const { data } = await request("merges", {
            keep_id: kept.id, merge_id: merged.id, user: userList.value, take_from_merged: [...taken], minutes: Object.fromEntries(minutes),
        });
        show(
            el("h1", { text: "The two records are now one" }),
            el("p", { class: "intro", text: `Player ${merged.id} is hidden, and its number now leads here. Every change is in the log.` }),
            playerCard(data.player),
            el("div", { class: "actions" }, el("button", { type: "button", class: "primary", text: "Back to the list", on: { click: () => showPairs() } })),
        );
    }));

    show(
        el("button", { type: "button", class: "back", text: "← All pairs", on: { click: () => showPairs() } }),
        el("h1", { text: "Are these the same person?" }),
        el("p", { class: "intro", text: preview.reasons.length ? sentence(preview.reasons) : "" }),
        ...warnings.map((warning) => el("p", { class: "warning", text: `${warning}.` })),
        el("div", { class: "card merge" },
            el("table", { class: "merge-table" },
                el("thead", {}, el("tr", {}, el("td"),
                    el("th", { scope: "col" }, "Keep", el("small", { text: `Player ${kept.id}` })), el("th", { scope: "col" }, "Hide", el("small", { text: `Player ${merged.id}` })),
                    el("th", { scope: "col", class: "after" }, "After"))),
                el("tbody", {}, ...DETAILS.map(chooseDetail)),
                el("tbody", {}, total("Matches", "matches", shared.length), total("Minutes", "minutes"), total("Goals", "goals"), total("Assists", "assists"), total("Shots", "shots"),
                    total("Yellow cards", "yellow_cards"), total("Red cards", "red_cards")),
            ),
            el("button", { type: "button", class: "quiet small", text: "Keep the other record instead", on: { click: () => showMerge(merged.id, kept.id) } }),
        ),
        shared.length > 0 && sharedMatches(shared, minutes, update),
        differentPeople(kept, merged, differentButton, decide),
        hint, mergeError,
    );
    page.querySelector(".decision").prepend(mergeButton);
    whenUserChanges = update;
    update();
    window.scrollTo(0, 0);
}

function sharedMatches(shared, minutes, update) {
    return el("section", { class: "card shared" },
        el("h2", { text: shared.length === 1 ? "Both records are in the same match" : `Both records are in ${shared.length} matches` }),
        el("p", { class: "intro", text: "This happens when a player is added again during a match. Enter the minutes they really played." }),
        ...shared.map((match) => el("label", { class: "match" },
            el("span", {}, `${match.home} v ${match.away}, ${showDate(match.played_on)}`,
                el("small", { text: `${match.kept_minutes} minutes in one record and ${match.merged_minutes} in the other` })),
            el("input", {
                type: "number", min: 0, max: match.length, value: match.suggested_minutes, inputmode: "numeric",
                on: { input: (event) => { minutes.set(match.match_id, event.target.value === "" ? NaN : Number(event.target.value)); update(); } },
            }))),
    );
}

function differentPeople(kept, merged, toggle, decide) {
    const error = errorLine();
    const reason = el("input", { type: "text", maxlength: 500, placeholder: "For example: brothers" });
    const save = el("button", { type: "submit", class: "secondary", text: "Save" });
    const form = el("form", {
        class: "different", hidden: true, novalidate: true,
        on: {
            submit: (event) => {
                event.preventDefault();
                if (reason.value.trim().length < 3) {
                    error.show("Say why they are different people.");
                    reason.focus();
                    return;
                }
                decide(error, async () => {
                    await request("duplicates/dismiss", { first_id: kept.id, second_id: merged.id, user: userList.value, reason: reason.value });
                    await showPairs(`${kept.name} and ${merged.name} are marked as different people.`);
                });
            },
        },
    }, el("label", {}, "Why are they different people?", reason), error, save);
    toggle.addEventListener("click", () => {
        form.hidden = !form.hidden;
        toggle.setAttribute("aria-expanded", String(!form.hidden));
        if (!form.hidden) reason.focus();
    });
    return el("div", {}, el("div", { class: "actions decision" }, toggle), form);
}

userList.addEventListener("change", () => whenUserChanges());

try {
    const { data } = await request("options");
    reviewers = data.reviewers;
    fillUsers(userList, data);
} catch {
    // The list below shows the same problem
}
await showPairs();
