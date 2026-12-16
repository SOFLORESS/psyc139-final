import { useState } from "react";
import { EXAMPLES } from "../examples.js";
import { dollars } from "../labels.js";
import { Bars } from "./Review.jsx";

// Made-up students: how each answered, the profile their answers produce,
// and a link to their real matches.
export default function Examples({ onSeeMatches, onBack }) {
  const [id, setId] = useState(EXAMPLES[0].id);
  const ex = EXAMPLES.find((e) => e.id === id);

  return (
    <section className="examples">
      <h2>Examples</h2>
      <p className="hint">
        Four made-up students answered the assessment in different ways. See
        how their answers shape their profile and which careers they match.
      </p>

      <div className="tabs" role="tablist" aria-label="Example students">
        {EXAMPLES.map((e) => (
          <button
            key={e.id}
            role="tab"
            aria-selected={e.id === id}
            className={e.id === id ? "primary" : ""}
            onClick={() => setId(e.id)}
          >
            {e.name}
          </button>
        ))}
      </div>

      <p className="example-summary">{ex.summary}</p>

      <h3>How {ex.name} answered</h3>
      <div className="example-answers">
        <div>
          <h4>Some of {ex.name}'s ratings</h4>
          <ul className="example-ratings">
            {ex.likert.map(([item, rating]) => (
              <li key={item}>
                <span>{item}</span>
                <strong>{rating}</strong>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h4>In {ex.name}'s words</h4>
          <dl className="example-open">
            {ex.open.map(([topic, text]) => (
              <div key={topic}>
                <dt>{topic}</dt>
                <dd>“{text}”</dd>
              </div>
            ))}
            <div>
              <dt>Lowest salary</dt>
              <dd>{dollars(ex.salary)} a year</dd>
            </div>
          </dl>
        </div>
      </div>

      <h3>{ex.name}'s profile</h3>
      <div className="columns">
        <Bars title="Interests" scores={ex.profile.interests} />
        <Bars title="What matters" scores={ex.profile.work_values} />
        <Bars title="Strongest work styles" scores={ex.profile.work_styles} top={6} />
      </div>

      <div className="buttons">
        <button onClick={onBack}>Back</button>
        <button className="primary" onClick={() => onSeeMatches(ex)}>
          See {ex.name}'s matches
        </button>
      </div>
    </section>
  );
}
