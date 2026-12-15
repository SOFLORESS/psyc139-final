import StepNav from "./StepNav.jsx";

// One construct's Likert items. Every item must be answered to move on.
export default function LikertStep({ section, values, onAnswer, ...nav }) {
  const unanswered = section.items.filter((i) => !values[i.id]).length;
  return (
    <section>
      <h2>{section.title}</h2>
      <p className="lead">{section.prompt}</p>
      <ol className="likert">
        {section.items.map((item) => (
          <li key={item.id}>
            <fieldset>
              <legend>{item.text}</legend>
              <div className="scale">
                {section.scale.map((labelText, index) => {
                  const value = index + 1;
                  return (
                    <label
                      key={value}
                      className={values[item.id] === value ? "chosen" : ""}
                    >
                      <input
                        type="radio"
                        name={item.id}
                        value={value}
                        checked={values[item.id] === value}
                        onChange={() => onAnswer(item.id, value)}
                      />
                      {labelText}
                    </label>
                  );
                })}
              </div>
            </fieldset>
          </li>
        ))}
      </ol>
      <StepNav
        {...nav}
        canNext={unanswered === 0}
        hint={
          unanswered
            ? `${unanswered} of ${section.items.length} left to answer.`
            : null
        }
      />
    </section>
  );
}
