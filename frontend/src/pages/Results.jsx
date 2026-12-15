import { useEffect, useState } from "react";
import { draftOutreach, explainMatch, getMatches } from "../api.js";
import { TERM_LABELS, dollars, percent } from "../labels.js";

// Ranked matches. Each one can be explained by Claude on request.
const SCHOOL = "vice-school";

// LinkedIn's own people search. VICE only builds the link; the student
// browses LinkedIn themselves, and no one's data passes through VICE.
function linkedInSearch(title, school) {
  const role = title.split(",")[0];
  const keywords = [role, school.trim()].filter(Boolean).join(" ");
  return `https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(keywords)}`;
}

export default function Results({ profile, warnings, onBack }) {
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [school, setSchool] = useState(() => localStorage.getItem(SCHOOL) ?? "");

  useEffect(() => localStorage.setItem(SCHOOL, school), [school]);

  useEffect(() => {
    let current = true;
    setResult(null);
    setError(null);
    getMatches(profile).then(
      (r) => current && setResult(r),
      (e) => current && setError(e.message),
    );
    return () => {
      current = false;
    };
  }, [profile]);

  return (
    <section>
      <h2>Your matches</h2>
      <button onClick={onBack}>Change my profile</button>
      {profile.calling_embedding == null && (
        <div className="warnings">
          <p>
            <strong>Calling</strong> is not scored for any job, because your
            answer about what draws you was blank or could not be processed.
          </p>
          {warnings.length > 0 && (
            <ul>
              {warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      {error && <p className="error">{error}</p>}
      {!result && !error && <p>Finding your matches...</p>}
      {result && (
        <>
          <p className="lead">
            The {result.matches.length} best fits out of {result.total_jobs}{" "}
            careers.
            {result.filtered_out > 0 &&
              ` ${result.filtered_out} were left out by your deal-breakers or minimum salary.`}
          </p>
          <div className="school">
            <label htmlFor="school">
              Your school (optional, to find alumni to talk with)
            </label>
            <input
              id="school"
              type="text"
              maxLength={100}
              placeholder="e.g. Harvey Mudd College"
              value={school}
              onChange={(e) => setSchool(e.target.value)}
            />
          </div>
          <ol className="matches">
            {result.matches.map((m) => (
              <MatchCard
                key={m.soc_code}
                match={m}
                profile={profile}
                school={school}
              />
            ))}
          </ol>
        </>
      )}
    </section>
  );
}

function MatchCard({ match, profile, school }) {
  const [explanation, setExplanation] = useState(null);
  const [state, setState] = useState("idle"); // idle | loading | error
  const [error, setError] = useState(null);
  const pay =
    dollars(match.median_wage) ??
    (match.hourly_median_wage != null
      ? `${dollars(match.hourly_median_wage)}/hour`
      : null);

  async function explain() {
    setState("loading");
    setError(null);
    try {
      setExplanation(await explainMatch(profile, match.soc_code));
      setState("idle");
    } catch (e) {
      setError(e.message);
      setState("error");
    }
  }

  return (
    <li className="match">
      <div className="match-head">
        <h3>{match.title}</h3>
        <span className="score">{percent(match.score)} fit</span>
      </div>
      {pay && <p className="pay">Median pay: {pay}</p>}
      <p>{match.description}</p>
      <div className="terms">
        {Object.entries(TERM_LABELS).map(([term, name]) => {
          const score = match.terms[term];
          return (
            <div className="bar-row" key={term}>
              <span className="bar-label">{name}</span>
              {score == null ? (
                <span className="not-scored">not scored</span>
              ) : (
                <>
                  <span className="bar">
                    <span style={{ width: percent(score) }} />
                  </span>
                  <span className="bar-value">{percent(score)}</span>
                </>
              )}
            </div>
          );
        })}
      </div>
      {match.notes.length > 0 && (
        <ul className="notes">
          {match.notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
      {explanation ? (
        <div className="explanation">
          <p>{explanation.summary}</p>
          {explanation.strengths.length > 0 && (
            <>
              <h4>Why it fits</h4>
              <ul>
                {explanation.strengths.map((p) => (
                  <li key={p.text}>
                    <strong>{TERM_LABELS[p.term]}:</strong> {p.text}
                  </li>
                ))}
              </ul>
            </>
          )}
          {explanation.concerns.length > 0 && (
            <>
              <h4>What to weigh</h4>
              <ul>
                {explanation.concerns.map((p) => (
                  <li key={p.text}>
                    <strong>{TERM_LABELS[p.term]}:</strong> {p.text}
                  </li>
                ))}
              </ul>
            </>
          )}
          <p className="hint">Written by AI (Claude) from the scores above.</p>
        </div>
      ) : (
        <button onClick={explain} disabled={state === "loading"}>
          {state === "loading" ? "Explaining..." : "Why this match?"}
        </button>
      )}
      {error && <p className="error">{error}</p>}
      <Connect match={match} profile={profile} school={school} explanation={explanation} />
    </li>
  );
}

function Connect({ match, profile, school, explanation }) {
  const [draft, setDraft] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [copied, setCopied] = useState(false);

  async function write() {
    setBusy(true);
    setError(null);
    try {
      const result = await draftOutreach(
        profile,
        match.soc_code,
        school.trim(),
        explanation,
      );
      setDraft(result.message);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(draft);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Could not copy. Select the text and copy it yourself.");
    }
  }

  return (
    <div className="connect">
      <h4>Talk to someone in this job</h4>
      <div className="add">
        <a
          className="button"
          href={linkedInSearch(match.title, school)}
          target="_blank"
          rel="noopener noreferrer"
        >
          Find people on LinkedIn
        </a>
        <button onClick={write} disabled={busy}>
          {busy ? "Writing..." : draft ? "Write a new draft" : "Draft a coffee-chat message"}
        </button>
      </div>
      {draft != null && (
        <>
          <textarea
            aria-label="Coffee-chat message"
            rows={8}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <div className="add">
            <button onClick={copy}>{copied ? "Copied" : "Copy message"}</button>
            <span className="hint">
              Drafted by AI (Claude). Fill in the [brackets] and make it yours
              before you send it.
            </span>
          </div>
        </>
      )}
      {error && <p className="error">{error}</p>}
    </div>
  );
}
