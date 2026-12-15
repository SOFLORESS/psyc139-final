// Plain-language names for the schema's keys.

export const TERM_LABELS = {
  interests: "Interests",
  work_values: "Values",
  work_styles: "Work style",
  environment: "Workplace",
  skills: "Skills",
  calling: "Calling",
};

export const TERM_HELP = {
  interests: "Doing activities you enjoy",
  work_values: "Getting what you value from a job",
  work_styles: "Suiting how you like to work",
  environment: "The setting you asked for",
  skills: "Using skills you have",
  calling: "Serving what you feel drawn to",
};

const SPECIAL = {
  realistic: "Realistic (hands-on)",
  investigative: "Investigative (ideas, science)",
  artistic: "Artistic (creating)",
  social: "Social (helping)",
  enterprising: "Enterprising (leading, persuading)",
  conventional: "Conventional (organizing)",
  long_hours: "Hours (0 = under 40/week, 1 = over 40)",
};

export function label(key) {
  if (SPECIAL[key]) return SPECIAL[key];
  const words = key.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export const percent = (score) => `${Math.round(score * 100)}%`;

export const dollars = (value) =>
  value == null
    ? null
    : value.toLocaleString("en-US", {
        style: "currency",
        currency: "USD",
        maximumFractionDigits: 0,
      });
