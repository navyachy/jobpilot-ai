export type NamedItem = { id?: string | null; name: string };

export type ExperienceItem = {
    id?: string | null;
    title: string;
    company: string;
    start: string;
    end: string;
    current: boolean;
    highlights: string[];
};

export type EducationItem = {
    id?: string | null;
    institution: string;
    degree: string;
    field: string;
    end_year: string;
};

export type VerifiedProfile = {
    skills: NamedItem[];
    experience: ExperienceItem[];
    education: EducationItem[];
    certifications: NamedItem[];
    languages: string[];
};

export type Profile = {
    full_name: string | null;
    headline: string | null;
    current_location: string | null;
    years_experience: number | null;
    notice_period_days: number | null;
    timezone: string;
    verified_profile: Partial<VerifiedProfile>;
    profile_confirmed_at: string | null;
    ai_consent: boolean;
    ai_consent_at: string | null;
};

export type SuggestedProfile = {
    headline: string;
    total_experience_years: number | null;
    skills: string[];
    experience: { title: string; company: string; start: string; end: string; current?: boolean; highlights: string[] }[];
    education: { institution: string; degree: string; field: string; end_year: string }[];
    certifications: string[];
    languages: string[];
    removed_unsupported: number;
};

export type SuggestionStatus = "not_requested" | "pending" | "ready" | "failed";

export type ResumeSummary = {
    id: string;
    label: string;
    original_filename: string | null;
    file_type: string;
    is_primary: boolean;
    suggestion_status: SuggestionStatus;
    char_count: number;
    created_at: string;
};

export type ResumeDetail = ResumeSummary & {
    content_text: string;
    suggested_profile: SuggestedProfile | null;
    updated_at: string;
    truncated?: boolean;
};

export function emptyVerifiedProfile(): VerifiedProfile {
    return { skills: [], experience: [], education: [], certifications: [], languages: [] };

}

export type WorkMode = "remote" | "hybrid" | "onsite";

export type Preferences = {
    target_titles: string[];
    industries: string[];
    locations: string[];
    work_modes: WorkMode[];
    min_salary: number | null;
    salary_currency: string | null;
    salary_period: "year" | "month" | "hour";
    excluded_titles: string[];
    excluded_companies: string[];
    excluded_keywords: string[];
    max_experience_gap_years: number | null;
    min_match_threshold: number;
    daily_review_cap: number;
    updated_at: string;
};