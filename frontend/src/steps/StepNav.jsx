// Back / Next buttons and progress, shared by every assessment step.
export default function StepNav({
  stepNumber,
  stepCount,
  onBack,
  onNext,
  nextLabel,
  canNext = true,
  busy = false,
  error = null,
  hint = null,
}) {
  return (
    <div className="step-nav">
      {error && <p className="error">{error}</p>}
      {hint && <p className="hint">{hint}</p>}
      <div className="buttons">
        <button onClick={onBack} disabled={!onBack || busy}>
          Back
        </button>
        <span className="progress">
          Step {stepNumber} of {stepCount}
        </span>
        <button className="primary" onClick={onNext} disabled={!canNext || busy}>
          {busy ? "Working... (this can take a minute)" : nextLabel}
        </button>
      </div>
    </div>
  );
}
