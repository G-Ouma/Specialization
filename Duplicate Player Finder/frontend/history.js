import { count, el, errorLine, fillUsers, playerCard, request, showDate, showResult, showTime } from "./common.js";

const page = document.getElementById("page");
const userList = document.getElementById("user");
let reviewers = [];
let whenUserChanges = () => {};

function show(...content) {
    whenUserChanges = () => {};
    showResult(page, ...content);
    window.scrollTo(0, 0);
}

// The list of merges

async function showHistory(message, problem) {
    let merges;
    try {
        ({ data: { merges } } = await request("merges"));
    } catch (error) {
        show(el("h1", { text: "History" }), el("p", { class: "error", role: "alert", text: error.message }));
        return;
    }
    show(
        el("h1", { text: "History" }),
        message && el("p", { class: "done", role: "status", text: message }),
        problem && el("p", { class: "warning", role: "alert", text: `${problem}.` }),
        el("p", { class: "intro", text: merges.length ? "Every merge, newest first. A merge that was undone stays in the list." : "No players have been merged yet." }),
        el("ul", { class: "pairs merges" }, ...merges.map(mergeRow)),
    );
}

function mergeRow(merge) {
    const names = merge.kept_name === merge.merged_name ? merge.kept_name : `${merge.merged_name} into ${merge.kept_name}`;
    return el("li", { class: `card ${merge.undone_at ? "undone" : ""}` },
        el("div", {},
            el("h2", { text: names }),
            el("p", { class: "record", text: `Merge ${merge.id} · player ${merge.merged_id} into player ${merge.kept_id}` }),
            el("p", { class: "why", text: `Merged by ${merge.merged_by}, ${showTime(merge.created_at)}${merge.reason ? `: ${merge.reason}` : ""}` }),
            merge.undone_at && el("p", { class: "why", text: `Undone by ${merge.undone_by}, ${showTime(merge.undone_at)}: ${merge.undo_reason}` }),
        ),
        merge.undone_at
            ? el("span", { class: "level", text: "Undone" })
            : el("button", { type: "button", class: "quiet", "aria-label": `Undo merge ${merge.id}, ${names}`, text: "Undo", on: { click: () => showUndo(merge) } }),
    );
}

// One merge: see what an undo does, then do it

async function showUndo(merge) {
    let preview;
    try {
        ({ data: preview } = await request(`merges/${merge.id}/undo/preview`, {}));
    } catch (error) {
        // For example, a newer merge has to be undone first
        await showHistory(null, error.message.replace(/\.$/, ""));
        return;
    }
    const { kept, restored, added_since, changed_since } = preview;
    const error = errorLine();
    const hint = el("p", { class: "hint" });
    const reason = el("input", { type: "text", maxlength: 500, placeholder: "For example: two brothers" });
    const undoButton = el("button", { type: "submit", class: "primary", text: "Undo this merge" });
    let busy = false;

    const update = () => {
        const isReviewer = reviewers.includes(userList.value);
        undoButton.disabled = busy || !isReviewer;
        hint.textContent = isReviewer ? "" : `Only a reviewer can undo a merge. Choose ${reviewers.join(" or ")} at the top.`;
    };
    const submit = async (event) => {
        event.preventDefault();
        if (reason.value.trim().length < 3) {
            error.show("Say why you are undoing this merge.");
            reason.focus();
            return;
        }
        busy = true;
        update();
        error.show();
        try {
            await request(`merges/${merge.id}/undo`, { user: userList.value, reason: reason.value });
            await showHistory(`Merge ${merge.id} was undone. ${kept.name} and ${restored.name} are two records again.`);
        } catch (problem) {
            error.show(problem.message);
            busy = false;
            update();
        }
    };

    const name = (id) => (id === kept.id ? `${kept.name} (player ${kept.id})` : `${restored.name} (player ${restored.id})`);
    const added = (item) => {
        const match = `${item.home} v ${item.away}, ${showDate(item.played_on)}`;
        return item.new_match
            ? `${match}: a new match${item.events ? ` with ${count(item.events, "event")}` : ""}, stays with ${name(item.player_id)}`
            : `${match}: ${count(item.events, "new event")}, ${item.player_id === kept.id ? "stays with" : "goes with the match to"} ${name(item.player_id)}`;
    };
    const checks = [...added_since.map(added), ...changed_since].map((text) => el("li", { text: `${text}.` }));

    show(
        el("button", { type: "button", class: "back", text: "← History", on: { click: () => showHistory() } }),
        el("h1", { text: `Undo merge ${merge.id}?` }),
        el("p", { class: "intro", text: "This is how the two records will look. Nothing has changed yet." }),
        el("div", { class: "two" },
            el("div", {}, el("p", { class: "label", text: "Kept record" }), playerCard(kept)),
            el("div", {}, el("p", { class: "label", text: "Comes back" }), playerCard(restored))),
        checks.length > 0 && el("section", { class: "card check" },
            el("h2", { text: "Check these after the undo" }),
            el("p", { class: "intro", text: "They were entered or changed after the merge, so the log can't say whose they are." }),
            el("ul", {}, ...checks)),
        el("form", { class: "different", novalidate: true, on: { submit } }, el("label", {}, "Why are you undoing it?", reason), hint, error, undoButton),
    );
    whenUserChanges = update;
    update();
}

userList.addEventListener("change", () => whenUserChanges());

try {
    const { data } = await request("options");
    reviewers = data.reviewers;
    fillUsers(userList, data);
} catch {
    // The list below shows the same problem
}
await showHistory();
