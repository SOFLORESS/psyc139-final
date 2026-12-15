// Calls to the VICE API (src/CONTRACT.md). Every function returns parsed
// JSON or throws an Error whose message can be shown to the student.

async function request(path, body) {
  const options = body
    ? {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }
    : {};
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("Could not reach the VICE server. Check your connection.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(errorMessage(response.status, data));
  }
  return data;
}

function errorMessage(status, data) {
  const detail = data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    return `Some answers are not valid: ${detail.map((d) => d.msg).join("; ")}`;
  }
  return `The server returned an error (HTTP ${status}).`;
}

export const getAssessment = () => request("/api/assessment");
export const buildProfile = (answers) => request("/api/profile", answers);
export const getMatches = (profile, topN = 20) =>
  request("/api/matches", { profile, top_n: topN });
export const explainMatch = (profile, socCode) =>
  request("/api/explanations", { profile, soc_code: socCode });
export const draftOutreach = (profile, socCode, school, explanation) =>
  request("/api/outreach", {
    profile,
    soc_code: socCode,
    school: school || null,
    explanation: explanation ?? null,
  });
export const suggestAssociations = (socCode) =>
  request("/api/associations", { soc_code: socCode });
export const getGems = (profile, topN = 20) =>
  request("/api/gems", { profile, top_n: topN });
export const findPlaces = (socCode) =>
  request("/api/places", { soc_code: socCode });
