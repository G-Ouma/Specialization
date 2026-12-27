// What both pages use

// Build an element. Text is always set as text, so a name can never run as code.
export function el(tag, options = {}, ...children) {
    const { text, on = {}, ...rest } = options;
    const element = document.createElement(tag);
    for (const [name, value] of Object.entries(rest)) {
        if (value !== undefined && value !== false) element.setAttribute(name, value === true ? "" : value);
    }
    for (const [event, handler] of Object.entries(on)) element.addEventListener(event, handler);
    if (text !== undefined) element.textContent = text;
    element.append(...children.filter(Boolean));
    return element;
}

export async function request(path, body) {
    const options = body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
    let response;
    try {
        response = await fetch(path, options);
    } catch {
        throw new Error("The server can't be reached. Check your connection and try again.");
    }
    const data = await response.json().catch(() => null);
    // A 409 with lookalikes means "likely already here", which the Add player page handles
    if (!response.ok && !data?.lookalikes) throw new Error(errorText(data));
    return { status: response.status, data };
}

function errorText(data) {
    if (typeof data?.detail === "string") return data.detail;
    if (Array.isArray(data?.detail)) {
        const names = { name: "Name", date_of_birth: "Date of birth", shirt_number: "Shirt number", reason: "Reason" };
        return data.detail.map((item) => `${names[item.loc.at(-1)] ?? "Form"}: ${item.msg.replace("Value error, ", "")}`).join(". ");
    }
    return "Something went wrong. Nothing was saved, so please try again.";
}

export function showDate(value) {
    return value && new Date(`${value}T00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

export function showTime(value) {
    return new Date(value).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function count(number, word) {
    return `${number} ${word}${number === 1 ? "" : word.endsWith("ch") ? "es" : "s"}`;
}

export function recordText(totals) {
    if (!totals.matches) return "No matches yet";
    return `${count(totals.matches, "match")}, ${count(totals.goals, "goal")}, ${count(totals.assists, "assist")}`;
}

export function playerCard(player) {
    const facts = [player.team, player.position, player.shirt_number && `Shirt ${player.shirt_number}`, player.date_of_birth && `Born ${showDate(player.date_of_birth)}`];
    return el("article", { class: "card" },
        el("div", { class: "card-top" }, el("h3", { text: player.name }), el("span", { class: "number", text: `Player ${player.id}` })),
        el("p", { class: "why", text: facts.filter(Boolean).join(" · ") || "No other details yet" }),
        el("p", { class: "record", text: recordText(player.totals) }),
    );
}

export function errorLine() {
    const line = el("p", { class: "error", role: "alert", hidden: true });
    line.show = (message) => { line.textContent = message ?? ""; line.hidden = !message; };
    return line;
}

export function sentence(reasons) {
    return `${reasons[0][0].toUpperCase()}${reasons.join(", ").slice(1)}.`;
}

export function showResult(result, ...content) {
    result.replaceChildren(...content.filter(Boolean));
    result.focus({ preventScroll: true });
    result.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}

// The list of made-up users. The choice is remembered, so both pages show the same one.
export function fillUsers(list, { users, reviewers }) {
    list.append(...users.map((user) => el("option", { value: user, text: reviewers.includes(user) ? `${user} (reviewer)` : user })));
    const remembered = localStorage.getItem("user");
    if (users.includes(remembered)) list.value = remembered;
    list.addEventListener("change", () => localStorage.setItem("user", list.value));
}
