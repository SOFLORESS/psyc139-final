import { useRef } from "react";

// Two full-screen intro panels before the assessment. The first star
// scrolls down to the second panel; the second star starts the assessment.
// Animations are CSS only and turn off for prefers-reduced-motion.

const LETTERS = [
  {
    letter: "V",
    word: "Values",
    question: "What parts of a job do you value?",
  },
  {
    letter: "I",
    word: "Interests",
    question: "What kinds of work are you interested in?",
  },
  {
    letter: "C",
    word: "Calling",
    question: "How do you think about your calling, and what is it?",
  },
  {
    letter: "E",
    word: "Environment",
    question: "What is your ideal work environment?",
  },
];

function prefersReducedMotion() {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

function Star() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d="M12 2.5l2.9 6.1 6.6.8-4.9 4.6 1.3 6.6L12 17.3l-5.9 3.3 1.3-6.6-4.9-4.6 6.6-.8z" />
    </svg>
  );
}

export default function Intro({ onStart }) {
  const second = useRef(null);

  function next() {
    second.current.scrollIntoView({
      behavior: prefersReducedMotion() ? "auto" : "smooth",
    });
    // Move keyboard focus with the scroll, to the next star.
    second.current.querySelector("button")?.focus({ preventScroll: true });
  }

  return (
    <div className="intro">
      <section className="intro-panel intro-title">
        <h1 className="intro-vice">VICE</h1>
        <p className="intro-tagline">
          Find careers that fit who you are
          <button className="star" aria-label="Continue" onClick={next}>
            <Star />
          </button>
        </p>
      </section>

      <section className="intro-panel intro-letters" ref={second}>
        <p className="intro-lead">We use your...</p>
        <ul className="vice-letters">
          {LETTERS.map((l) => (
            <li key={l.letter}>
              <span className="vice-letter" aria-hidden="true">
                {l.letter}
              </span>
              <span className="vice-word">
                <strong>{l.word}</strong>
                <span>{l.question}</span>
              </span>
            </li>
          ))}
        </ul>
        <p className="intro-lead">
          to find careers for you
          <button className="star" aria-label="Start the assessment" onClick={onStart}>
            <Star />
          </button>
        </p>
      </section>
    </div>
  );
}
