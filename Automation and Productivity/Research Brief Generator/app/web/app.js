import { showBrief, closeEvidence } from "./brief.js";
import { api, element } from "./helpers.js";

const main = document.getElementById("main");
const library = document.getElementById("library");
const signOut = document.getElementById("sign-out");
const POLL_MS = 1500;

let setup = null;
let timer = null;
let visit = 0; // goes up on every page change, so a slow reply can't draw over a newer page

// ---------- Signing in ----------

function drawSignIn(session) {
    library.replaceChildren();
    if (session.problem) {
        main.replaceChildren(element("section", { class: "progress" }, element("h1", {}, "Not open yet"), element("p", { class: "lead" }, session.problem)));
        return;
    }
    const input = element("input", { id: "password", type: "password", autocomplete: "current-password", required: "" });
    const button = element("button", { class: "button primary", type: "submit" }, "Sign in");
    const error = element("p", { class: "error", role: "alert", hidden: "" });
    const form = element("form", { class: "request" },
        element("h1", {}, "Sign in"),
        element("p", { class: "lead" }, "Each brief uses the owner's search and AI credits, so this page needs a password."),
        element("label", { for: "password" }, "Password"), input, error, button);
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        button.disabled = true;
        error.hidden = true;
        try {
            await api("/api/session", { password: input.value });
            await draw();
        } catch (problem) {
            error.textContent = problem.message;
            error.hidden = false;
            button.disabled = false;
            input.select();
        }
    });
    main.replaceChildren(form);
    input.focus();
}

signOut.addEventListener("click", async () => {
    await api("/api/session", undefined, "DELETE");
    setup = null;
    draw();
});

// ---------- Saved briefs ----------

async function drawLibrary() {
    const briefs = await api("/api/briefs");
    if (!briefs.length) {
        library.replaceChildren(element("p", {}, "Briefs you write are kept here."));
        return;
    }
    const states = { working: "Being written", failed: "Didn't finish" };
    library.replaceChildren(element("ul", {}, ...briefs.map((brief) => {
        const link = element("a", { href: `#/brief/${brief.id}` }, brief.topic,
            element("small", {}, states[brief.status] ?? new Date(brief.created_at).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" })));
        if (location.hash === `#/brief/${brief.id}`) link.setAttribute("aria-current", "page");
        return element("li", {}, link);
    })));
}

// ---------- Request form ----------

function drawForm(previous) {
    const form = document.getElementById("form-template").content.cloneNode(true).querySelector("form");
    const keys = form.querySelector("[data-keys]");
    const error = form.querySelector("[data-error]");
    const button = form.querySelector("button");

    if (setup.problem) {
        keys.textContent = setup.problem;
        keys.hidden = false;
    }
    form.querySelector("[data-depths]").append(...setup.depths.map((depth) => element("label", {},
        element("input", { type: "radio", name: "depth", value: depth.id, ...(depth.id === "standard" ? { checked: "" } : {}) }),
        depth.name,
        element("span", {}, `Up to ${depth.sources} sources, ${depth.credits} Tavily credits`),
    )));

    if (previous) {
        form.topic.value = previous.topic;
        form.notes.value = previous.options.notes;
        form.depth.value = previous.options.depth;
        form.period.value = previous.options.period;
        form.sites.value = previous.options.sites.join(", ");
        form.querySelector("details").open = previous.options.period !== "any" || previous.options.sites.length > 0;
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        error.hidden = true;
        button.disabled = true;
        try {
            const { id } = await api("/api/briefs", {
                topic: form.topic.value, notes: form.notes.value, depth: form.depth.value, period: form.period.value,
                sites: form.sites.value.split(/[\s,]+/).filter(Boolean), refresh: form.refresh.checked,
            });
            location.hash = `#/brief/${id}`;
        } catch (problem) {
            error.textContent = problem.message;
            error.hidden = false;
            button.disabled = false;
        }
    });

    main.replaceChildren(form);
    if (!previous) form.topic.focus();
}

// ---------- Progress ----------

function drawProgress(saved) {
    const current = Math.max(0, setup.steps.findIndex((step) => step.id === saved.step));
    main.replaceChildren(element("section", { class: "progress" },
        element("h1", {}, saved.topic),
        element("ol", { "aria-live": "polite" }, ...setup.steps.map((step, index) => element("li",
            { class: index < current ? "done" : index === current ? "now" : "" },
            step.name, index === current && saved.detail ? element("span", {}, saved.detail) : "",
        ))),
        element("p", { class: "hint" }, "You can leave this page. The brief will be in the list when it's done."),
    ));
}

function drawFailure(saved) {
    const again = element("button", { class: "button primary", type: "button" }, "Try again");
    again.addEventListener("click", () => drawForm(saved));
    main.replaceChildren(element("section", { class: "progress" },
        element("h1", {}, saved.topic),
        element("p", { class: "error", role: "alert" }, saved.error),
        element("div", { class: "actions" }, again, deleteButton(saved.id)),
    ));
}

function deleteButton(id) {
    const button = element("button", { class: "button", type: "button" }, "Delete");
    button.addEventListener("click", async () => {
        if (!button.dataset.sure) {
            button.dataset.sure = "yes";
            button.textContent = "Delete for good?";
            return;
        }
        await api(`/api/briefs/${id}`, undefined, "DELETE");
        location.hash = "#/";
    });
    button.addEventListener("blur", () => {
        delete button.dataset.sure;
        button.textContent = "Delete";
    });
    return button;
}

// ---------- Moving between pages ----------

async function draw() {
    clearTimeout(timer);
    const thisVisit = ++visit;
    document.body.classList.remove("reading");
    closeEvidence();

    try {
        const session = await api("/api/session");
        if (thisVisit !== visit) return;
        signOut.hidden = !(session.needs_password && session.signed_in);
        if (!session.signed_in) {
            drawSignIn(session);
            return;
        }
        setup ??= await api("/api/setup");
        await drawLibrary();
        const id = location.hash.match(/^#\/brief\/(\d+)$/)?.[1];
        if (thisVisit !== visit) return;
        if (id) await follow(id, thisVisit);
        else drawForm();
    } catch (problem) {
        if (thisVisit === visit) main.replaceChildren(element("p", { class: "error", role: "alert" }, problem.message));
    }
}

async function follow(id, thisVisit) {
    const saved = await api(`/api/briefs/${id}`);
    if (thisVisit !== visit) return;

    if (saved.status === "working") {
        drawProgress(saved);
        timer = setTimeout(async () => {
            try {
                await follow(id, thisVisit);
            } catch (problem) {
                if (thisVisit === visit) main.replaceChildren(element("p", { class: "error", role: "alert" }, problem.message));
            }
        }, POLL_MS);
        return;
    }
    await drawLibrary();
    if (thisVisit !== visit) return;
    if (saved.status === "failed") drawFailure(saved);
    else showBrief(main, saved, deleteButton(saved.id));
}

window.addEventListener("hashchange", () => {
    draw();
    window.scrollTo(0, 0);
    main.focus({ preventScroll: true });
});
draw();
