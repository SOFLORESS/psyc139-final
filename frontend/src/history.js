// Past results, kept only in this browser (localStorage). Nothing is sent
// to the server. A result can be downloaded as a file and uploaded again,
// for example on another device.

const KEY = "vice-history";
const LIMIT = 20; // keep the newest results only
export const FILE_KIND = "vice-results";

export function loadHistory() {
  try {
    const list = JSON.parse(localStorage.getItem(KEY));
    return Array.isArray(list) ? list.filter(isEntry) : [];
  } catch {
    return [];
  }
}

function store(list) {
  localStorage.setItem(KEY, JSON.stringify(list.slice(0, LIMIT)));
}

export function newId() {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

// Add a result, or update the one with the same id, and put it first.
export function saveResult(entry) {
  const rest = loadHistory().filter((e) => e.id !== entry.id);
  store([entry, ...rest]);
}

export function deleteResult(id) {
  store(loadHistory().filter((e) => e.id !== id));
}

const isObject = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

// Only the shape the app needs to show a result. The server still
// validates the profile itself when the results page asks for matches.
function isEntry(e) {
  return (
    isObject(e) &&
    typeof e.id === "string" &&
    typeof e.savedAt === "string" &&
    !Number.isNaN(Date.parse(e.savedAt)) &&
    isObject(e.profile) &&
    isObject(e.profile.interests) &&
    isObject(e.profile.weights) &&
    (e.warnings === undefined ||
      (Array.isArray(e.warnings) && e.warnings.every((w) => typeof w === "string")))
  );
}

export function toFile(entry) {
  return JSON.stringify({ kind: FILE_KIND, version: 1, ...entry }, null, 2);
}

// Parse an uploaded results file. Throws an Error with a readable message.
export function fromFile(text) {
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error("That file is not a VICE results file.");
  }
  if (!isObject(data) || data.kind !== FILE_KIND) {
    throw new Error("That file is not a VICE results file.");
  }
  const entry = {
    id: typeof data.id === "string" ? data.id : newId(),
    savedAt: data.savedAt,
    profile: data.profile,
    warnings: data.warnings ?? [],
  };
  if (!isEntry(entry)) throw new Error("That results file is incomplete or damaged.");
  return entry;
}

// The three strongest interests, for a one-line summary.
export function topInterests(profile, labelOf) {
  return Object.entries(profile.interests)
    .filter(([, v]) => typeof v === "number")
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3)
    .map(([k]) => labelOf(k).split(" (")[0]);
}
