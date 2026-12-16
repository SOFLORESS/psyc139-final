import { useEffect, useRef, useState } from "react";
import Fig from "../components/Fig.jsx";

// Two full-screen intro panels before the assessment, shown one at a time.
// The first fig fades to the second panel; the second fig fades into the
// assessment. Fades turn off for prefers-reduced-motion.

export const FADE_MS = 450;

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

export function prefersReducedMotion() {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

export default function Intro({ onStart, onHistory, onExamples }) {
  const [panel, setPanel] = useState("title");
  const [leaving, setLeaving] = useState(false);
  const current = useRef(null);
  const moved = useRef(false);

  // Fade the current panel out, then run `then`.
  function fadeOut(then) {
    if (leaving) return;
    setLeaving(true);
    setTimeout(then, prefersReducedMotion() ? 0 : FADE_MS);
  }

  function next() {
    fadeOut(() => {
      moved.current = true;
      setPanel("letters");
      setLeaving(false);
      window.scrollTo(0, 0);
    });
  }

  // Move focus to the new panel's fig after the switch. preventScroll
  // keeps the page still; the fig shows focus only for keyboard users.
  useEffect(() => {
    if (moved.current)
      current.current?.querySelector("button")?.focus({ preventScroll: true });
  }, [panel]);

  const cls = `intro-panel fade-in${leaving ? " fade-out" : ""}`;

  return (
    <div className="intro">
      <nav className="intro-nav">
        <button className="link" onClick={onExamples}>
          Examples
        </button>
        <button className="link" onClick={onHistory}>
          My results
        </button>
      </nav>
      {panel === "title" ? (
        <section className={`${cls} intro-title`} ref={current} key="title">
          <h1 className="intro-vice">VICE</h1>
          <p className="intro-tagline">
            Find careers that fit who you are
            <button className="fig" aria-label="Continue" onClick={next}>
              <Fig />
            </button>
          </p>
        </section>
      ) : (
        <section className={`${cls} intro-letters`} ref={current} key="letters">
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
            <button
              className="fig"
              aria-label="Start the assessment"
              onClick={() => fadeOut(onStart)}
            >
              <Fig />
            </button>
          </p>
        </section>
      )}
    </div>
  );
}
