import { useState } from "react";
import { TERM_HELP, TERM_LABELS, label, percent } from "../labels.js";

// The profile draft, for the student to check and correct before matching.
// Every AI-extracted item shows the student's own words behind it.
export default function Review({ draft, profile, options, onChange, onBack, onDone }) {
  const quotes = Object.fromEntries(draft.evidence.map((e) => [e.field, e.quote]));
  const set = (key, value) => onChange({ ...profile, [key]: value });
  const setIn = (key, sub, value) => set(key, { ...profile[key], [sub]: value });
  const removeIn = (key, sub) => {
    const { [sub]: _, ...rest } = profile[key];
    set(key, rest);
  };
  const anyWeight = Object.values(profile.weights).some((w) => w > 0);
  const salaryInvalid = profile.min_salary != null && !(profile.min_salary >= 0);

  return (
    <section>
      <h2>Your profile</h2>
      <p className="lead">
        This is what VICE learned from your answers. Check it and change
        anything that does not sound like you, then see your matches.
      </p>
      {draft.warnings.length > 0 && (
        <ul className="warnings">
          {draft.warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      )}

      <h3>From your ratings</h3>
      <div className="columns">
        <Bars title="Interests" scores={profile.interests} />
        <Bars title="What matters to you" scores={profile.work_values} />
        <Bars title="Your strongest work styles" scores={profile.work_styles} top={6} />
      </div>
      <p className="hint">To change these, go back and change your ratings.</p>

      <h3>How much each part of a match counts</h3>
      {Object.entries(TERM_LABELS).map(([term, name]) => (
        <Slider
          key={term}
          name={name}
          help={TERM_HELP[term]}
          value={profile.weights[term] ?? 0}
          onChange={(v) => setIn("weights", term, v)}
          quote={quotes[`weights.${term}`]}
        />
      ))}
      {!anyWeight && <p className="error">At least one part must count.</p>}

      <h3>Your ideal workplace</h3>
      <p className="hint">0% means none of it, 100% means all the time.</p>
      <ScoreList
        values={profile.work_context}
        choices={options.work_context}
        quotes={quotes}
        prefix="work_context"
        onSet={(k, v) => setIn("work_context", k, v)}
        onRemove={(k) => removeIn("work_context", k)}
        addLabel="Add a workplace preference"
      />

      <h3>Deal-breakers</h3>
      <DealBreakers
        list={profile.deal_breakers}
        choices={options.work_context}
        quotes={quotes}
        onChange={(list) => set("deal_breakers", list)}
      />

      <h3>Your skills</h3>
      <p className="hint">How strong you are in each skill.</p>
      <ScoreList
        values={profile.skills}
        choices={options.skills}
        quotes={quotes}
        prefix="skills"
        onSet={(k, v) => setIn("skills", k, v)}
        onRemove={(k) => removeIn("skills", k)}
        addLabel="Add a skill"
      />

      <h3>Lowest salary you would take</h3>
      <input
        type="number"
        min="0"
        step="1000"
        aria-label="Lowest yearly salary in US dollars"
        placeholder="No minimum"
        value={profile.min_salary ?? ""}
        onChange={(e) =>
          set("min_salary", e.target.value === "" ? null : Number(e.target.value))
        }
      />
      {profile.calling_embedding == null && (
        <p className="hint">
          Calling fit is not used, because there is no answer about what draws
          you (or it could not be processed).
        </p>
      )}

      <div className="buttons">
        <button onClick={onBack}>Back to the questions</button>
        <button
          className="primary"
          disabled={!anyWeight || salaryInvalid}
          onClick={onDone}
        >
          See my matches
        </button>
      </div>
    </section>
  );
}

export function Bars({ title, scores, top }) {
  let entries = Object.entries(scores);
  if (top) entries = entries.sort((a, b) => b[1] - a[1]).slice(0, top);
  return (
    <div className="bars">
      <h4>{title}</h4>
      {entries.map(([key, score]) => (
        <div className="bar-row" key={key}>
          <span className="bar-label" title={label(key)}>
            {label(key)}
          </span>
          <span className="bar">
            <span style={{ width: percent(score) }} />
          </span>
          <span className="bar-value">{percent(score)}</span>
        </div>
      ))}
    </div>
  );
}

function Quote({ text }) {
  if (!text) return null;
  return <p className="quote">You wrote: “{text}”</p>;
}

function Slider({ name, help, value, onChange, quote, onRemove }) {
  return (
    <div className="slider">
      <label>
        <span className="slider-name">
          {name}
          {help && <small> {help}</small>}
        </span>
        <input
          type="range"
          min="0"
          max="1"
          step="0.05"
          value={value}
          onChange={(e) => onChange(Number(e.target.value))}
        />
        <span className="bar-value">{percent(value)}</span>
      </label>
      {onRemove && (
        <button className="link" onClick={onRemove}>
          Remove
        </button>
      )}
      <Quote text={quote} />
    </div>
  );
}

function ScoreList({ values, choices, quotes, prefix, onSet, onRemove, addLabel }) {
  const [adding, setAdding] = useState("");
  const unused = choices.filter((c) => !(c in values));
  return (
    <div>
      {Object.keys(values).length === 0 && <p className="hint">None yet.</p>}
      {Object.entries(values).map(([key, value]) => (
        <Slider
          key={key}
          name={label(key)}
          value={value}
          onChange={(v) => onSet(key, v)}
          onRemove={() => onRemove(key)}
          quote={quotes[`${prefix}.${key}`]}
        />
      ))}
      <div className="add">
        <select
          aria-label={addLabel}
          value={adding}
          onChange={(e) => setAdding(e.target.value)}
        >
          <option value="">{addLabel}...</option>
          {unused.map((c) => (
            <option key={c} value={c}>
              {label(c)}
            </option>
          ))}
        </select>
        <button
          disabled={!adding}
          onClick={() => {
            onSet(adding, 0.5);
            setAdding("");
          }}
        >
          Add
        </button>
      </div>
    </div>
  );
}

function DealBreakers({ list, choices, quotes, onChange }) {
  const [dimension, setDimension] = useState("");
  const [direction, setDirection] = useState("at_most");
  const [level, setLevel] = useState(0.25);
  return (
    <div>
      {list.length === 0 && <p className="hint">None. Every job can be shown.</p>}
      <ul className="deal-breakers">
        {list.map((d, index) => (
          <li key={`${d.dimension}-${index}`}>
            <strong>{label(d.dimension)}</strong>
            {d.at_most != null && <> at most {percent(d.at_most)}</>}
            {d.at_most != null && d.at_least != null && <> and</>}
            {d.at_least != null && <> at least {percent(d.at_least)}</>}{" "}
            <button
              className="link"
              onClick={() => onChange(list.filter((_, i) => i !== index))}
            >
              Remove
            </button>
            <Quote text={quotes[`deal_breakers.${d.dimension}`]} />
          </li>
        ))}
      </ul>
      <div className="add">
        <select
          aria-label="Deal-breaker workplace item"
          value={dimension}
          onChange={(e) => setDimension(e.target.value)}
        >
          <option value="">Add a deal-breaker...</option>
          {choices.map((c) => (
            <option key={c} value={c}>
              {label(c)}
            </option>
          ))}
        </select>
        <select
          aria-label="Direction"
          value={direction}
          onChange={(e) => setDirection(e.target.value)}
        >
          <option value="at_most">at most</option>
          <option value="at_least">at least</option>
        </select>
        <input
          type="range"
          aria-label="Level"
          min="0"
          max="1"
          step="0.05"
          value={level}
          onChange={(e) => setLevel(Number(e.target.value))}
        />
        <span className="bar-value">{percent(level)}</span>
        <button
          disabled={!dimension}
          onClick={() => {
            onChange([...list, { dimension, [direction]: level }]);
            setDimension("");
          }}
        >
          Add
        </button>
      </div>
    </div>
  );
}
