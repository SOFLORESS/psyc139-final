import StepNav from "./StepNav.jsx";

const MAX_LENGTH = 3000;

// A group of open-ended prompts that share a section. Answers are optional.
export default function OpenStep({ group, values, onAnswer, ...nav }) {
  return (
    <section>
      <h2>{group.title}</h2>
      <p className="lead">
        Write as much or as little as you like. A few honest sentences work
        best. You can skip any question.
      </p>
      {group.prompts.map((prompt) => (
        <div className="open" key={prompt.id}>
          <label htmlFor={prompt.id}>{prompt.text}</label>
          <textarea
            id={prompt.id}
            rows={5}
            maxLength={MAX_LENGTH}
            value={values[prompt.id] ?? ""}
            onChange={(e) => onAnswer(prompt.id, e.target.value)}
          />
        </div>
      ))}
      <StepNav {...nav} />
    </section>
  );
}
