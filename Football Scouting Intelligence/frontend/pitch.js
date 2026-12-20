// "Pick on the pitch": choose your formation, tap a shirt, then pick what you need from that position.
// Relies on home.js (homeState, newHomeSearch, setPressed, showHomeMessage) and NEEDS from shortlist.js.

// What each kind of spot is, the position it searches and the needs that fit it (first = default)
const PITCH_SPOTS = {
    ST: {label: "Striker", position: "Striker", roles: ["goalscorer", "target_man", "creator"]},
    W: {label: "Winger", position: "Winger", roles: ["creator", "goalscorer", "crosser"]},
    WM: {label: "Wide midfielder", position: "Winger", roles: ["crosser", "creator", "goalscorer"]},
    AM: {label: "Attacking midfielder", position: "Attacking Midfielder", roles: ["creator", "goalscorer", "progressor", "ball_keeper"]},
    CM: {label: "Central midfielder", position: "Midfielder", roles: ["progressor", "creator", "ball_keeper", "ball_winner", "tackler"]},
    DM: {label: "Defensive midfielder", position: "Midfielder", roles: ["ball_winner", "tackler", "ball_keeper", "progressor"]},
    FB: {label: "Full-back", position: "Fullback", roles: ["crosser", "tackler", "progressor"]},
    // The data doesn't separate wing-backs yet, so they are ranked with full-backs
    WB: {label: "Wing-back", position: "Fullback", roles: ["crosser", "progressor", "tackler"]},
    CB: {label: "Centre-back", position: "Centre Back", roles: ["centre_back", "progressor", "tackler"]},
    GK: {label: "Goalkeeper", position: "Goalkeeper", roles: ["goalkeeper"]},
};

// Shirts per formation: [short name on the shirt, kind of spot, left %, top %]. Attack is at the top.
const BACK_FOUR = [["LB", "FB", 15, 70], ["CB", "CB", 37, 77], ["CB", "CB", 63, 77], ["RB", "FB", 85, 70]];
const BACK_THREE = [["CB", "CB", 25, 75], ["CB", "CB", 50, 76], ["CB", "CB", 75, 75]];
const KEEPER = [["GK", "GK", 50, 92]];
const FORMATIONS = {
    "4-3-3": [["ST", "ST", 50, 13], ["LW", "W", 18, 21], ["RW", "W", 82, 21], ["CM", "CM", 30, 43], ["CM", "CM", 70, 43], ["DM", "DM", 50, 56], ...BACK_FOUR, ...KEEPER],
    "4-2-3-1": [["ST", "ST", 50, 12], ["LW", "W", 17, 29], ["AM", "AM", 50, 31], ["RW", "W", 83, 29], ["DM", "DM", 33, 52], ["DM", "DM", 67, 52], ...BACK_FOUR, ...KEEPER],
    "4-4-2": [["ST", "ST", 36, 14], ["ST", "ST", 64, 14], ["LM", "WM", 14, 41], ["CM", "CM", 37, 47], ["CM", "CM", 63, 47], ["RM", "WM", 86, 41], ...BACK_FOUR, ...KEEPER],
    "3-5-2": [["ST", "ST", 36, 13], ["ST", "ST", 64, 13], ["CM", "CM", 30, 38], ["CM", "CM", 70, 38], ["DM", "DM", 50, 53], ["LWB", "WB", 11, 50], ["RWB", "WB", 89, 50], ...BACK_THREE, ...KEEPER],
    "3-4-3": [["ST", "ST", 50, 12], ["LW", "W", 18, 20], ["RW", "W", 82, 20], ["CM", "CM", 37, 47], ["CM", "CM", 63, 47], ["LWB", "WB", 11, 44], ["RWB", "WB", 89, 44], ...BACK_THREE, ...KEEPER],
    "5-3-2": [["ST", "ST", 36, 13], ["ST", "ST", 64, 13], ["CM", "CM", 28, 40], ["CM", "CM", 72, 40], ["DM", "DM", 50, 52], ["LWB", "WB", 10, 63], ["CB", "CB", 29, 75], ["CB", "CB", 50, 77], ["CB", "CB", 71, 75], ["RWB", "WB", 90, 63], ...KEEPER],
    "4-3-2-1": [["ST", "ST", 50, 12], ["AM", "AM", 32, 27], ["AM", "AM", 68, 27], ["CM", "CM", 22, 47], ["DM", "DM", 50, 53], ["CM", "CM", 78, 47], ...BACK_FOUR, ...KEEPER],
};
const FORMATION_KEY = "scouting-formation";

const pitchSelect = document.getElementById("pitch-formation");
const pitchField = document.getElementById("pitch-field");
const roleChips = document.getElementById("home-role-chips");
let pitchSpot = null;  // the kind of spot the scout tapped, e.g. "WB"

Object.keys(FORMATIONS).forEach(name => pitchSelect.append(new Option(name, name)));
pitchSelect.value = FORMATIONS[localStorage.getItem(FORMATION_KEY)] ? localStorage.getItem(FORMATION_KEY) : "4-3-3";

function drawPitch() {
    pitchField.querySelectorAll(".pitch-spot").forEach(spot => spot.remove());
    FORMATIONS[pitchSelect.value].forEach(([shirt, kind, left, top]) => {
        const spot = el("button", "pitch-spot", shirt);
        spot.type = "button";
        spot.style.left = `${left}%`;
        spot.style.top = `${top}%`;
        spot.dataset.kind = kind;
        spot.setAttribute("aria-pressed", "false");
        spot.setAttribute("aria-label", PITCH_SPOTS[kind].label);
        spot.addEventListener("click", () => pickSpot(spot));
        pitchField.append(spot);
    });
}

function pickSpot(spot) {
    setPressed(".pitch-spot", spot);
    const info = PITCH_SPOTS[spot.dataset.kind];
    if (!info.roles.length) {
        pitchSpot = null;
        roleChips.hidden = true;
        showHomeMessage(`We don't rank ${info.label.toLowerCase()}s yet. Try another position.`);
        document.getElementById("home-results-title").textContent = `${info.label}s`;
        return;
    }
    pitchSpot = spot.dataset.kind;
    searchSpot(info.roles[0]);
    document.getElementById("home-results-title").scrollIntoView({behavior: "smooth", block: "start"});
}

function searchSpot(role) {
    const info = PITCH_SPOTS[pitchSpot];
    Object.assign(homeState, {role, position: info.position, label: info.label});
    renderRoleChips();
    newHomeSearch();
}

// Above the results: the other needs this position can be searched for
function renderRoleChips() {
    const info = PITCH_SPOTS[pitchSpot];
    const chips = info.roles.map(role => {
        const chip = el("button", "role-chip", NEEDS[role]?.name || role);
        chip.type = "button";
        chip.setAttribute("aria-pressed", String(role === homeState.role));
        chip.addEventListener("click", () => searchSpot(role));
        return chip;
    });
    roleChips.replaceChildren(el("span", "role-chips-label", `${info.label}: what do you need?`), ...chips);
    roleChips.hidden = false;
}

// A need card search is not tied to a pitch position
function clearPitchChoice() {
    pitchSpot = null;
    roleChips.hidden = true;
    setPressed(".pitch-spot", null);
}
document.querySelectorAll(".need-card").forEach(card => card.addEventListener("click", clearPitchChoice));

pitchSelect.addEventListener("change", () => {
    localStorage.setItem(FORMATION_KEY, pitchSelect.value);
    drawPitch();
});

drawPitch();
