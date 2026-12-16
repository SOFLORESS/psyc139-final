import { useEffect, useMemo, useState } from "react";
import { buildProfile, getAssessment } from "./api.js";
import LikertStep from "./steps/LikertStep.jsx";
import OpenStep from "./steps/OpenStep.jsx";
import SalaryStep from "./steps/SalaryStep.jsx";
import Fig from "./components/Fig.jsx";
import Intro from "./pages/Intro.jsx";
import Review from "./pages/Review.jsx";
import Results from "./pages/Results.jsx";

// Answers live only in this browser (localStorage) so a student can leave
// and come back. Nothing is stored on the server.
const SAVED = "vice-progress";

function loadSaved() {
  try {
    return JSON.parse(localStorage.getItem(SAVED)) ?? {};
  } catch {
    return {};
  }
}

const EMPTY = { likert: {}, open: {}, salary: "" };

export default function App() {
  const saved = useMemo(loadSaved, []);
  const [assessment, setAssessment] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [answers, setAnswers] = useState(saved.answers ?? EMPTY);
  const [step, setStep] = useState(saved.step ?? 0);
  const [draft, setDraft] = useState(saved.draft ?? null);
  const [profile, setProfile] = useState(saved.profile ?? null);
  const [page, setPage] = useState(saved.page ?? "intro");
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);

  useEffect(() => {
    getAssessment().then(setAssessment, (e) => setLoadError(e.message));
  }, []);

  useEffect(() => {
    localStorage.setItem(
      SAVED,
      JSON.stringify({ answers, step, draft, profile, page }),
    );
  }, [answers, step, draft, profile, page]);

  // One step per construct, then the open prompts grouped by section, then pay.
  const steps = useMemo(() => {
    if (!assessment) return [];
    const out = assessment.sections.map((s) => ({ kind: "likert", section: s }));
    const groups = [];
    for (const prompt of assessment.open_prompts) {
      const last = groups.at(-1);
      if (last && last.title === prompt.section) last.prompts.push(prompt);
      else groups.push({ title: prompt.section, prompts: [prompt] });
    }
    out.push(...groups.map((g) => ({ kind: "open", group: g })));
    out.push({ kind: "salary", prompt: assessment.salary_prompt });
    return out;
  }, [assessment]);

  function startOver() {
    if (!window.confirm("Clear all your answers and start over?")) return;
    setAnswers(EMPTY);
    setStep(0);
    setDraft(null);
    setProfile(null);
    setPage("intro");
    window.scrollTo(0, 0);
  }

  function go(to) {
    setStep(to);
    window.scrollTo(0, 0);
  }

  async function submit() {
    setSubmitting(true);
    setSubmitError(null);
    const salary = answers.salary === "" ? null : Number(answers.salary);
    try {
      const result = await buildProfile({
        likert: answers.likert,
        open: answers.open,
        min_salary: salary,
      });
      setDraft(result);
      setProfile(result.profile);
      setPage("review");
      window.scrollTo(0, 0);
    } catch (e) {
      setSubmitError(e.message);
    } finally {
      setSubmitting(false);
    }
  }

  let body;
  if (loadError) {
    body = <p className="error">Could not load the questions: {loadError}</p>;
  } else if (!assessment) {
    body = <p>Loading the assessment...</p>;
  } else if (page === "review" && draft) {
    body = (
      <Review
        draft={draft}
        profile={profile}
        options={assessment.options}
        onChange={setProfile}
        onBack={() => setPage("assessment")}
        onDone={() => {
          setPage("results");
          window.scrollTo(0, 0);
        }}
      />
    );
  } else if (page === "results" && profile) {
    body = <Results
        profile={profile}
        warnings={draft?.warnings ?? []}
        onBack={() => setPage("review")}
      />;
  } else {
    const current = steps[Math.min(step, steps.length - 1)];
    const isLast = step >= steps.length - 1;
    const nav = {
      stepNumber: step + 1,
      stepCount: steps.length,
      onBack: step > 0 ? () => go(step - 1) : null,
      onNext: isLast ? submit : () => go(step + 1),
      nextLabel: isLast ? "Build my profile" : "Next",
      busy: submitting,
      error: submitError,
    };
    if (current.kind === "likert") {
      body = (
        <LikertStep
          section={current.section}
          values={answers.likert}
          onAnswer={(id, value) =>
            setAnswers((a) => ({ ...a, likert: { ...a.likert, [id]: value } }))
          }
          {...nav}
        />
      );
    } else if (current.kind === "open") {
      body = (
        <OpenStep
          group={current.group}
          values={answers.open}
          onAnswer={(id, text) =>
            setAnswers((a) => ({ ...a, open: { ...a.open, [id]: text } }))
          }
          {...nav}
        />
      );
    } else {
      body = (
        <SalaryStep
          prompt={current.prompt}
          value={answers.salary}
          onAnswer={(salary) => setAnswers((a) => ({ ...a, salary }))}
          missing={missingLikert(assessment, answers.likert)}
          {...nav}
        />
      );
    }
  }

  if (page === "intro") {
    return (
      <Intro
        onStart={() => {
          setPage("assessment");
          window.scrollTo(0, 0);
        }}
      />
    );
  }

  return (
    <div className="app fade-in">
      <header>
        <h1 className="brand">
          VICE
          <span className="brand-fig">
            <Fig />
          </span>
        </h1>
        <p className="tagline">Find careers that fit who you are</p>
        <button className="link" onClick={startOver}>
          Start over
        </button>
      </header>
      <main>{body}</main>
      <footer>
        Interest items from the O*NET Interest Profiler Short Form. Job data
        from O*NET and the U.S. Bureau of Labor Statistics.
      </footer>
    </div>
  );
}

function missingLikert(assessment, likert) {
  return assessment.sections.flatMap((s) => s.items).filter((i) => !likert[i.id])
    .length;
}
