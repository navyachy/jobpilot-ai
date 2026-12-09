export type PackAnswer = { question: string; answer: string };

export type PackFlag = {
  field: string;
  sentence: string;
  terms: string[];
  numbers: string[];
};

export type Pack = {
  summary: string;
  cover_letter: string;
  answers: PackAnswer[];
  flags: PackFlag[];
  placeholders: string[];
  edited_by_user: boolean;
  generated_at: string;
  updated_at: string;
};