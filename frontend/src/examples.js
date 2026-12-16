// Made-up students that show how different answers lead to different
// profiles and matches. Each profile is written by hand to follow from the
// sample answers, the way the scoring step would. The matches are real:
// the Examples page sends each profile to /api/matches.
// The calling term is left out (no embedding), so it shows as not scored.

const STYLES = [
  "achievement_orientation", "adaptability", "attention_to_detail",
  "cautiousness", "cooperation", "dependability", "empathy", "humility",
  "initiative", "innovation", "integrity", "intellectual_curiosity",
  "leadership_orientation", "optimism", "perseverance", "self_confidence",
  "self_control", "sincerity", "social_orientation", "stress_tolerance",
  "tolerance_for_ambiguity",
];

// All 21 work styles at a middle 0.5, except the ones a student stood out on.
function styles(overrides) {
  return Object.fromEntries(STYLES.map((s) => [s, overrides[s] ?? 0.5]));
}

const EQUAL = {
  interests: 1, work_values: 1, work_styles: 1, environment: 1, skills: 1, calling: 1,
};

export const EXAMPLES = [
  {
    id: "maya",
    name: "Maya",
    summary: "Loves helping people one on one and wants meaningful, steady work.",
    likert: [
      ["Give career guidance to people", "Strongly like"],
      ["Teach sign language to people who are deaf or hard of hearing", "Like"],
      ["Build kitchen cabinets", "Dislike"],
      ["You can do things for other people", "Extremely important"],
      ["You are paid well compared with others", "Moderately important"],
      ["I notice how other people are feeling.", "Very much like me"],
    ],
    open: [
      ["Success", "The day a student I tutor finally got fractions and told me math wasn't scary anymore."],
      ["Workplace", "A small team, mostly indoors, with time to talk with people instead of rushing."],
      ["Deal-breakers", "No jobs with lots of conflict or yelling."],
      ["Skills", "Listening and explaining things in a way that clicks for someone."],
    ],
    salary: 45000,
    profile: {
      interests: { realistic: 0.15, investigative: 0.45, artistic: 0.4, social: 0.95, enterprising: 0.3, conventional: 0.35 },
      work_values: { achievement: 0.7, working_conditions: 0.55, recognition: 0.35, relationships: 0.95, support: 0.75, independence: 0.5 },
      work_styles: styles({ empathy: 0.95, cooperation: 0.85, sincerity: 0.85, social_orientation: 0.8, dependability: 0.8, leadership_orientation: 0.3 }),
      weights: { ...EQUAL, work_values: 1.5 },
      work_context: { contact_with_others: 0.9, indoors: 0.9, time_pressure: 0.3, conflict: 0.1 },
      deal_breakers: [{ dimension: "conflict", at_most: 0.6 }],
      min_salary: 45000,
      skills: { active_listening: 0.9, instructing: 0.85, social_perceptiveness: 0.85, speaking: 0.7 },
      calling_embedding: null,
    },
  },
  {
    id: "leo",
    name: "Leo",
    summary: "Hands-on and outdoorsy; wants to build and fix real things.",
    likert: [
      ["Build kitchen cabinets", "Strongly like"],
      ["Set up and operate machines to make products", "Like"],
      ["Write books or plays", "Strongly dislike"],
      ["You can plan your work with little supervision", "Very important"],
      ["The physical working conditions are good", "Slightly important"],
      ["I keep going when a task gets difficult.", "Very much like me"],
    ],
    open: [
      ["Success", "Finishing a deck with my uncle and seeing it hold a whole party."],
      ["Workplace", "Outside or in a shop, moving around, a small crew, not stuck at a desk."],
      ["Deal-breakers", "No sitting at a computer all day."],
      ["Skills", "Fixing engines and figuring out why something broke."],
    ],
    salary: 50000,
    profile: {
      interests: { realistic: 0.95, investigative: 0.5, artistic: 0.2, social: 0.3, enterprising: 0.4, conventional: 0.35 },
      work_values: { achievement: 0.85, working_conditions: 0.5, recognition: 0.45, relationships: 0.5, support: 0.5, independence: 0.85 },
      work_styles: styles({ perseverance: 0.9, dependability: 0.85, adaptability: 0.75, stress_tolerance: 0.75, social_orientation: 0.3, attention_to_detail: 0.7 }),
      weights: { ...EQUAL, skills: 1.5 },
      work_context: { outdoors: 0.8, standing: 0.8, sitting: 0.2, hazards: 0.5, freedom_to_decide: 0.7 },
      deal_breakers: [{ dimension: "sitting", at_most: 0.75 }],
      min_salary: 50000,
      skills: { repairing: 0.9, troubleshooting: 0.85, equipment_maintenance: 0.8, installation: 0.7 },
      calling_embedding: null,
    },
  },
  {
    id: "priya",
    name: "Priya",
    summary: "Curious and analytical; likes data, puzzles and quiet focus.",
    likert: [
      ["Develop a way to better predict the weather", "Strongly like"],
      ["Conduct chemical experiments", "Like"],
      ["Sell merchandise at a department store", "Strongly dislike"],
      ["You can try out your own ideas", "Extremely important"],
      ["You can tell other people what to do", "Not important"],
      ["I'm comfortable working on problems with no clear answer.", "Mostly like me"],
    ],
    open: [
      ["Success", "When my model of campus bike traffic matched the real counts within 5%."],
      ["Workplace", "Quiet, flexible hours, a few smart colleagues, freedom to pick my approach."],
      ["Deal-breakers", "No lots of public speaking."],
      ["Skills", "Programming and statistics; I lose hours cleaning data."],
    ],
    salary: 80000,
    profile: {
      interests: { realistic: 0.35, investigative: 0.95, artistic: 0.45, social: 0.25, enterprising: 0.2, conventional: 0.65 },
      work_values: { achievement: 0.9, working_conditions: 0.7, recognition: 0.5, relationships: 0.4, support: 0.5, independence: 0.9 },
      work_styles: styles({ intellectual_curiosity: 0.95, attention_to_detail: 0.85, tolerance_for_ambiguity: 0.8, innovation: 0.8, social_orientation: 0.25, leadership_orientation: 0.25 }),
      weights: { ...EQUAL, interests: 1.5 },
      work_context: { sitting: 0.8, indoors: 0.95, freedom_to_decide: 0.85, public_speaking: 0.1, contact_with_others: 0.35 },
      deal_breakers: [{ dimension: "public_speaking", at_most: 0.5 }],
      min_salary: 80000,
      skills: { programming: 0.85, mathematics: 0.9, critical_thinking: 0.85, systems_analysis: 0.7 },
      calling_embedding: null,
    },
  },
  {
    id: "sam",
    name: "Sam",
    summary: "Creative and outgoing; wants to make things people see and to lead projects.",
    likert: [
      ["Create special effects for movies", "Strongly like"],
      ["Start your own business", "Like"],
      ["Inventory supplies using a hand-held computer", "Strongly dislike"],
      ["You get credit for the work you do", "Very important"],
      ["The job is steady and secure", "Slightly important"],
      ["I like taking charge and giving direction.", "Mostly like me"],
    ],
    open: [
      ["Success", "Directing our club's short film and hearing the whole room laugh at the right moment."],
      ["Workplace", "A busy studio with lots of people, new projects all the time, room to pitch ideas."],
      ["Deal-breakers", "No doing the same task over and over."],
      ["Skills", "Pitching ideas, storyboarding, and getting a team excited."],
    ],
    salary: 55000,
    profile: {
      interests: { realistic: 0.3, investigative: 0.35, artistic: 0.95, social: 0.55, enterprising: 0.8, conventional: 0.1 },
      work_values: { achievement: 0.8, working_conditions: 0.4, recognition: 0.85, relationships: 0.6, support: 0.45, independence: 0.8 },
      work_styles: styles({ innovation: 0.95, self_confidence: 0.85, leadership_orientation: 0.75, optimism: 0.8, adaptability: 0.8, attention_to_detail: 0.35 }),
      weights: { ...EQUAL },
      work_context: { contact_with_others: 0.8, teamwork: 0.8, repetition: 0.1, freedom_to_decide: 0.8, time_pressure: 0.6 },
      deal_breakers: [{ dimension: "repetition", at_most: 0.6 }],
      min_salary: 55000,
      skills: { persuasion: 0.8, speaking: 0.75, coordination: 0.7, technology_design: 0.5 },
      calling_embedding: null,
    },
  },
];
