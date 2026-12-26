import { api, element, longDate } from "./helpers.js";

const evidence = document.getElementById("evidence");
const CITATION = /\[(\d+(?:, \d+)*)\]/g;
let pressed = null;

export function showBrief(main, saved, deleteButton) {
    const { brief } = saved;
    const flags = brief.checks.left;
    const cited = brief.sources.filter((source) => source.cited);
    const text = (value) => value.split(/\n\s*\n/).map((part) => element("p", {}, ...rich(part, brief.sources, flags)));
    const list = (items) => element("ul", {}, ...items.map((item) => element("li", {}, ...rich(item, brief.sources, flags))));

    const article = element("article", { class: "brief" },
        element("h1", {}, brief.title),
        element("p", { class: "meta" }, `${longDate(brief.date)} · ${cited.length} sources cited`),
        element("div", { class: "actions" },
            ...[["pdf", "PDF"], ["word", "Word"], ["markdown", "Markdown"]].map(([kind, name]) =>
                element("a", { class: "button", href: `/api/briefs/${saved.id}/download/${kind}`, download: "" }, `Download ${name}`)),
            deleteButton),
        element("p", { class: "checked" }, `${brief.checks.summary} An AI wrote this draft, so read the sources behind any point you plan to act on.`),
    );

    section(article, "Summary", text(brief.summary));
    section(article, "Background", text(brief.background));
    section(article, "Findings", brief.findings.flatMap((finding) => [
        element("h3", {}, ...rich(finding.heading, brief.sources, flags)),
        ...text(finding.text),
        element("p", { class: "support" }, finding.support),
    ]));
    if (brief.disagreements.length) section(article, "Where the sources disagree", [list(brief.disagreements)]);
    section(article, "What this means", text(brief.implications));
    if (brief.recommendations.length) {
        section(article, "Recommendations", [element("ul", {}, ...brief.recommendations.map((item) => element("li", {},
            element("strong", {}, ...rich(item.action, brief.sources, flags)), " ", ...rich(item.reason, brief.sources, flags))))]);
    }
    if (brief.gaps.length) section(article, "What the sources don't answer", [list(brief.gaps)]);
    drawQuestions(article, saved);
    drawSources(article, "Sources", cited);
    drawSources(article, "Also found, not cited", brief.sources.filter((source) => !source.cited));

    main.replaceChildren(article);
    document.body.classList.add("reading");
    evidence.hidden = false;
    evidence.replaceChildren(element("p", { class: "empty" }, "Select a number in the text to see the source it came from here."));
}

function section(article, heading, content) {
    if (content.length) article.append(element("h2", {}, heading), ...content);
}

// ---------- Text with citations and warnings ----------

function rich(text, sources, flags) {
    const nodes = [];
    let rest = text;
    for (const flag of flags) {
        const start = rest.indexOf(flag.sentence);
        if (start < 0 || !flag.sentence) continue;
        nodes.push(...withCitations(rest.slice(0, start), sources),
            element("mark", { class: "flagged" }, ...withCitations(flag.sentence, sources)),
            element("span", { class: "flag-note" }, `Check this yourself: ${flag.problem}`));
        rest = rest.slice(start + flag.sentence.length);
    }
    return [...nodes, ...withCitations(rest, sources)];
}

function withCitations(text, sources) {
    const nodes = [];
    let from = 0;
    for (const match of text.matchAll(CITATION)) {
        const before = text.slice(from, match.index);
        nodes.push(before);
        // What the citation backs: the words just before it, used to find the closest passage
        const claim = before.trim() || text.slice(0, match.index);
        from = match.index + match[0].length;
        const group = element("span", { class: "cites" });
        for (const number of match[1].split(", ")) {
            const source = sources.find((item) => item.id === Number(number));
            if (!source) continue;
            const button = element("button", { class: "cite", type: "button", "aria-pressed": "false", "aria-label": `Source ${number}: ${source.title}` }, number);
            button.addEventListener("click", () => openEvidence(button, source, claim));
            group.append(button);
        }
        // Keeps the full stop on the same line as the number
        const stop = text.slice(from).match(/^[.,;:]/)?.[0] ?? "";
        group.append(stop);
        from += stop.length;
        nodes.push(group);
    }
    return [...nodes, text.slice(from)];
}

// ---------- The source beside the text ----------

function openEvidence(button, source, claim) {
    pressed?.setAttribute("aria-pressed", "false");
    pressed = button;
    button.setAttribute("aria-pressed", "true");

    const close = element("button", { class: "button close", type: "button" }, "Close");
    close.addEventListener("click", () => {
        closeEvidence();
        button.focus();
    });
    evidence.replaceChildren(close,
        element("h2", {}, `${source.id}. `, element("a", { href: source.url, target: "_blank", rel: "noopener noreferrer" }, source.title)),
        element("p", { class: "where" }, details(source)),
        element("p", { class: "passage" }, ...withClosestPassage(source.text, claim)),
    );
    evidence.classList.add("open");
    evidence.scrollTop = 0;
    const mark = evidence.querySelector("mark");
    if (mark && mark.offsetTop > evidence.clientHeight * 0.7) evidence.scrollTop = mark.offsetTop - 120;
}

export function closeEvidence() {
    pressed?.setAttribute("aria-pressed", "false");
    pressed = null;
    evidence.classList.remove("open");
    if (!document.body.classList.contains("reading")) evidence.hidden = true;
}

/** Highlights the sentence in the source that shares the most words and figures with the claim. */
function withClosestPassage(text, claim) {
    const words = (value) => new Set(value.toLowerCase().match(/\d[\d,.]*\d|\d|\p{L}{4,}/gu) ?? []);
    const wanted = words(claim);
    const parts = text.match(/[^.!?\n]+(?:[.!?](?!\s|$)[^.!?\n]*)*[.!?\n]*\s*/g) ?? [text];
    let best = -1;
    let bestScore = 2; // two shared words is chance, not a match
    parts.forEach((part, index) => {
        let score = 0;
        for (const word of words(part)) if (wanted.has(word)) score += /\d/.test(word) ? 3 : 1;
        if (score > bestScore) [best, bestScore] = [index, score];
    });
    return parts.map((part, index) => (index === best ? element("mark", {}, part) : part));
}

function details(source) {
    return [source.site, source.kind, source.sells && "Sells in this field", source.published ? `Published ${longDate(source.published)}` : "No date found", source.doubt && `Weak source: ${source.doubt}`].filter(Boolean).join(" · ");
}

function drawSources(article, heading, sources) {
    if (!sources.length) return;
    section(article, heading, [element("ol", { class: "sources" }, ...sources.map((source) => element("li", {},
        element("span", {}, `${source.id}.`),
        element("div", {}, element("a", { href: source.url, target: "_blank", rel: "noopener noreferrer" }, source.title), element("small", {}, details(source))),
    )))]);
}

// ---------- Follow-up questions ----------

function drawQuestions(article, saved) {
    const answers = element("div", { "aria-live": "polite" });
    const input = element("input", { "aria-label": "Your question", maxlength: "500", placeholder: "Ask something the brief didn't cover" });
    const button = element("button", { class: "button primary", type: "submit" }, "Ask");
    const error = element("p", { class: "error", role: "alert", hidden: "" });
    const form = element("form", { class: "ask" }, input, button);
    const add = (answer) => answers.append(element("div", { class: "answer" },
        element("h3", {}, answer.question),
        ...answer.text.split(/\n\s*\n/).map((part) => element("p", {}, ...rich(part, saved.brief.sources, answer.problems)))));

    saved.questions.forEach(add);
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (!input.value.trim()) return;
        error.hidden = true;
        button.disabled = true;
        button.textContent = "Reading";
        try {
            add(await api(`/api/briefs/${saved.id}/questions`, { question: input.value }));
            input.value = "";
        } catch (problem) {
            error.textContent = problem.message;
            error.hidden = false;
        }
        button.disabled = false;
        button.textContent = "Ask";
    });
    section(article, "Ask the sources", [element("p", {}, "Answers come only from the sources this brief collected."), answers, form, error]);
}
