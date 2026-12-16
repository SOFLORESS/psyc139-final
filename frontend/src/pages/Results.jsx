import { useEffect, useState } from "react";
import {
  draftOutreach,
  explainMatch,
  findPlaces,
  getGems,
  getMatches,
  suggestAssociations,
} from "../api.js";
import { TERM_LABELS, dollars, percent } from "../labels.js";

// Ranked matches. Each one can be explained by Claude on request.
const SCHOOL = "vice-school";
const GEM_POOL = 100; // the API's default pool for /api/gems
const BEST_FITS = 20; // how many jobs the Best fits view shows

// LinkedIn's own people search. VICE only builds the link; the student
// browses LinkedIn themselves, and no one's data passes through VICE.
function linkedInSearch(title, school) {
  const role = title.split(",")[0];
  const keywords = [role, school.trim()].filter(Boolean).join(" ");
  return `https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(keywords)}`;
}

// Verified sources the app links to; the AI suggestions only add to these.
const webSearch = (name) =>
  `https://www.google.com/search?q=${encodeURIComponent(name)}`;
const careerOneStop = (title) =>
  `https://www.careeronestop.org/Toolkit/Training/find-professional-associations.aspx?keyword=${encodeURIComponent(title.split(",")[0])}`;

export default function Results({
  profile,
  warnings,
  onBack,
  backLabel = "Change my profile",
}) {
  const [view, setView] = useState("best"); // best | gems
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [school, setSchool] = useState(() => localStorage.getItem(SCHOOL) ?? "");

  useEffect(() => localStorage.setItem(SCHOOL, school), [school]);

  useEffect(() => {
    let current = true;
    setResult(null);
    setError(null);
    (view === "gems" ? getGems : getMatches)(profile).then(
      (r) => current && setResult(r),
      (e) => current && setError(e.message),
    );
    return () => {
      current = false;
    };
  }, [profile, view]);

  return (
    <section>
      <h2>Your matches</h2>
      <div className="add">
        <button onClick={onBack}>{backLabel}</button>
        <div className="tabs" role="tablist">
          <button
            role="tab"
            aria-selected={view === "best"}
            className={view === "best" ? "primary" : ""}
            onClick={() => setView("best")}
          >
            Best fits
          </button>
          <button
            role="tab"
            aria-selected={view === "gems"}
            className={view === "gems" ? "primary" : ""}
            onClick={() => setView("gems")}
          >
            Hidden gems
          </button>
        </div>
      </div>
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
            {view === "gems"
              ? `The rarest jobs among your strong fits, not the best fits among rare jobs. Hidden gems starts from your ${GEM_POOL} best fits and shows the ${result.matches.length} that the fewest people in the US do, so a gem can sit far down your fit list. They are here to show good fits you may never have heard of.`
              : `The ${result.matches.length} best fits out of ${result.total_jobs} careers.`}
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
                showRank={view === "gems"}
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

function MatchCard({ match, profile, school, showRank }) {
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
      {showRank && (
        <p className="rank">
          #{match.fit_rank} of your fits
          {match.fit_rank <= BEST_FITS && (
            <span className="tag">Also in your best fits</span>
          )}
        </p>
      )}
      {pay && <p className="pay">Median pay: {pay}</p>}
      {match.employment != null && (
        <p className="workers">
          About {match.employment.toLocaleString("en-US")} people do this job
          in the US.
        </p>
      )}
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

const NOTE_LIMIT = 200; // LinkedIn connection notes on free accounts

function Connect({ match, profile, school, explanation }) {
  const [draft, setDraft] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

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
      setDraft({ note: result.connection_note, message: result.message });
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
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
          {busy
            ? "Writing..."
            : draft
              ? "Write new drafts"
              : "Draft a coffee-chat message"}
        </button>
      </div>
      {draft != null && (
        <>
          <Draft
            label="LinkedIn connection note"
            help="Send this with your connection request (Connect, then Add a note)."
            rows={3}
            limit={NOTE_LIMIT}
            value={draft.note}
            onChange={(note) => setDraft({ ...draft, note })}
          />
          <Draft
            label="Longer message"
            help="For email, an alumni network, or LinkedIn once they accept."
            rows={8}
            value={draft.message}
            onChange={(message) => setDraft({ ...draft, message })}
          />
          <p className="hint">
            Drafted by AI (Claude). Fill in the [brackets] and make them yours
            before you send them.
          </p>
        </>
      )}
      {error && <p className="error">{error}</p>}
      <Groups match={match} />
      <UnexpectedPlaces match={match} />
    </div>
  );
}

function Draft({ label, help, rows, limit, value, onChange }) {
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState(null);
  const over = limit != null && value.length > limit;

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setError(null);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Could not copy. Select the text and copy it yourself.");
    }
  }

  return (
    <div className="draft">
      <label>
        <strong>{label}</strong> <span className="hint">{help}</span>
        <textarea rows={rows} value={value} onChange={(e) => onChange(e.target.value)} />
      </label>
      <div className="add">
        <button onClick={copy}>{copied ? "Copied" : "Copy"}</button>
        {limit != null && (
          <span className={over ? "error" : "hint"}>
            {value.length}/{limit} characters
            {over && ". LinkedIn will cut this off, so shorten it."}
          </span>
        )}
      </div>
      {error && <p className="error">{error}</p>}
    </div>
  );
}

function Groups({ match }) {
  const [groups, setGroups] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function load() {
    setBusy(true);
    setError(null);
    try {
      setGroups((await suggestAssociations(match.soc_code)).associations);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="groups">
      <h4>Groups to explore</h4>
      {groups ? (
        <>
          <ul>
            {groups.map((g) => (
              <li key={g.name}>
                <a href={webSearch(g.name)} target="_blank" rel="noopener noreferrer">
                  {g.name}
                </a>
                : {g.why}
              </li>
            ))}
          </ul>
          <p className="hint">
            Suggested by AI (Claude). Check that each group is active before
            reaching out.
          </p>
        </>
      ) : (
        <button onClick={load} disabled={busy}>
          {busy ? "Finding groups..." : "Suggest professional associations"}
        </button>
      )}
      {error && <p className="error">{error}</p>}
      <p>
        <a
          href={careerOneStop(match.title)}
          target="_blank"
          rel="noopener noreferrer"
        >
          Find more on CareerOneStop
        </a>{" "}
        <span className="hint">(U.S. Department of Labor association finder)</span>
      </p>
    </div>
  );
}

function UnexpectedPlaces({ match }) {
  const [places, setPlaces] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function search() {
    setBusy(true);
    setError(null);
    try {
      setPlaces((await findPlaces(match.soc_code)).places);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="places">
      <h4>Unexpected places</h4>
      {places == null ? (
        <button onClick={search} disabled={busy}>
          {busy ? "Searching the web... (this can take a minute)" : "Find unexpected places"}
        </button>
      ) : places.length === 0 ? (
        <p className="hint">No surprising places with a solid source turned up.</p>
      ) : (
        <>
          <ul>
            {places.map((p) => (
              <li key={p.name}>
                <strong>{p.name}</strong>: {p.what}{" "}
                <a href={p.source_url} target="_blank" rel="noopener noreferrer">
                  Source: {p.source_title || "link"}
                </a>
              </li>
            ))}
          </ul>
          <p className="hint">
            Found by AI (Claude) with a web search. Sources may be old, so check
            them before reaching out.
          </p>
        </>
      )}
      {error && <p className="error">{error}</p>}
    </div>
  );
}
