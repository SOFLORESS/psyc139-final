import StepNav from "./StepNav.jsx";

// The salary floor, then submit everything.
export default function SalaryStep({ prompt, value, onAnswer, missing, ...nav }) {
  const invalid = value !== "" && !(Number(value) >= 0);
  return (
    <section>
      <h2>{prompt.section}</h2>
      <div className="open">
        <label htmlFor="salary">{prompt.text}</label>
        <input
          id="salary"
          type="number"
          min="0"
          step="1000"
          inputMode="numeric"
          placeholder="e.g. 50000"
          value={value}
          onChange={(e) => onAnswer(e.target.value)}
        />
        {invalid && <p className="error">Enter a number of dollars, or leave it blank.</p>}
      </div>
      <p className="lead">
        Next, VICE builds your profile. Your written answers are read by an AI
        model (Claude) to find your priorities, workplace preferences and
        skills, and you can check and change everything it finds.
      </p>
      <StepNav
        {...nav}
        canNext={!invalid && missing === 0}
        hint={missing ? `${missing} rating questions are still unanswered.` : null}
      />
    </section>
  );
}
