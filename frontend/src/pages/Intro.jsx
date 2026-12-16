import { useRef } from "react";

// Two full-screen intro panels before the assessment. The first fig
// scrolls down to the second panel; the second fig starts the assessment.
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

// A halved fig in the palette: puce skin, pale flesh, sangria pulp,
// drab stem and seeds.
function Fig() {
  return (
    <svg viewBox="0 0 32 40" aria-hidden="true" focusable="false">
      <path className="fig-stem" d="M14.6 7.5 L15 3.2 Q16 1.8 17.4 2.6 L17.4 7.5 Z" />
      <path
        className="fig-skin"
        d="M16 6 C13.4 9 12.6 12 9.4 15 C4.2 19.4 3 27 5.8 32.4 C9 38.4 23 38.4 26.2 32.4 C29 27 27.8 19.4 22.6 15 C19.4 12 18.6 9 16 6 Z"
      />
      <path
        className="fig-flesh"
        d="M16 9 C14 11.6 13.4 13.8 10.8 16.4 C6.4 20.2 5.4 26.6 7.8 31.2 C10.6 36.2 21.4 36.2 24.2 31.2 C26.6 26.6 25.6 20.2 21.2 16.4 C18.6 13.8 18 11.6 16 9 Z"
      />
      <path
        className="fig-pulp"
        d="M16 15 C13.6 17.4 9.6 19.8 9.4 25.4 C9.2 30.6 12.6 33.6 16 33.6 C19.4 33.6 22.8 30.6 22.6 25.4 C22.4 19.8 18.4 17.4 16 15 Z"
      />
      <g className="fig-seeds">
        <circle cx="13" cy="22" r="0.7" />
        <circle cx="19" cy="22" r="0.7" />
        <circle cx="16" cy="20" r="0.7" />
        <circle cx="11.8" cy="26.6" r="0.7" />
        <circle cx="20.2" cy="26.6" r="0.7" />
        <circle cx="14.4" cy="25" r="0.7" />
        <circle cx="17.6" cy="25" r="0.7" />
        <circle cx="13.4" cy="29.8" r="0.7" />
        <circle cx="18.6" cy="29.8" r="0.7" />
        <circle cx="16" cy="28" r="0.7" />
      </g>
    </svg>
  );
}

export default function Intro({ onStart }) {
  const second = useRef(null);

  function next() {
    second.current.scrollIntoView({
      behavior: prefersReducedMotion() ? "auto" : "smooth",
    });
    // Move keyboard focus with the scroll, to the next fig.
    second.current.querySelector("button")?.focus({ preventScroll: true });
  }

  return (
    <div className="intro">
      <section className="intro-panel intro-title">
        <h1 className="intro-vice">VICE</h1>
        <p className="intro-tagline">
          Find careers that fit who you are
          <button className="fig" aria-label="Continue" onClick={next}>
            <Fig />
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
          <button className="fig" aria-label="Start the assessment" onClick={onStart}>
            <Fig />
          </button>
        </p>
      </section>
    </div>
  );
}
