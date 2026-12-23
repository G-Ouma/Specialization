// Builds elements from text, never from HTML, so words from a web page can't run as code.
export function element(name, attributes = {}, ...children) {
    const made = document.createElement(name);
    for (const [key, value] of Object.entries(attributes)) made.setAttribute(key, value);
    made.append(...children);
    return made;
}

export async function api(path, body, method = body ? "POST" : "GET") {
    let response;
    try {
        response = await fetch(path, {
            method,
            headers: body ? { "Content-Type": "application/json" } : {},
            body: body ? JSON.stringify(body) : undefined,
        });
    } catch {
        throw new Error("The app isn't answering. Check that it's still running, then reload this page.");
    }
    if (response.status === 204) return null;
    const reply = await response.json().catch(() => ({}));
    if (response.ok) return reply;
    const detail = Array.isArray(reply.detail) ? reply.detail[0].msg.replace(/^Value error, /, "") : reply.detail;
    throw new Error(detail || "Something went wrong. The details are in the window where the app is running.");
}

export function longDate(value) {
    const date = new Date(`${value}T00:00:00`);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
}
