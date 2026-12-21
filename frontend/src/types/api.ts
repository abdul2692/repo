export interface User {
  id: string;
  email: string;
  display_name: string;
  created_at: string;
}

export interface UsageSummary {
  plan: "free" | "pro";
  repos_this_month: number;
  repos_limit: number;
  sandbox_runs_today: number;
  sandbox_runs_limit: number | null;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface MeResponse {
  user: User;
  usage: UsageSummary;
}

export interface Repo {
  id: string;
  owner_id: string;
  title: string;
  source_url: string;
  status: "queued" | "cloning" | "parsing" | "analysing" | "generating" | "validating" | "ready" | "failed";
  progress_step: string;
  summary: string | null;
  architecture: string | null;
  languages: string[];
  file_count: number;
  error_message: string | null;
  created_at: string;
}

export interface RepoStatus {
  id: string;
  status: Repo["status"];
  progress_step: string;
  error_message: string | null;
  steps: { status: string; label: string }[];
}

export interface Feature {
  id: string;
  repo_id: string;
  feature_key: string;
  title: string;
  description: string;
  files_involved: string[];
  sort_order: number;
  exercise_id: string | null;
  created_at: string;
}

export interface Question {
  id: string;
  repo_id: string;
  feature_id: string | null;
  type: "conceptual" | "trade-off" | "debugging" | "what-if";
  difficulty: "easy" | "medium" | "hard";
  question: string;
  answer: string;
  source_file: string;
  line_start: number | null;
  line_end: number | null;
  validation_score: number;
  created_at: string;
}

export interface ExerciseStep {
  id: string;
  order: number;
  title: string;
  instructions: string;
  hint_count: number;
  unlocked_hints: string[];
}

export interface Exercise {
  id: string;
  feature_id: string;
  repo_id: string;
  repo_title: string;
  title: string;
  language: "python" | "javascript";
  scaffold_files: Record<string, string>;
  verified: boolean;
  pass_rate: number;
  steps: ExerciseStep[];
  latest_code: Record<string, string> | null;
  latest_steps_passed: boolean[];
  completed: boolean;
}

export interface StepRunResult {
  step_id: string;
  order: number;
  title: string;
  passed: boolean;
  output: string;
  error: string | null;
}

export interface RunExerciseResponse {
  attempt_id: string;
  results: StepRunResult[];
  all_passed: boolean;
  runs_used_today: number;
  daily_limit: number | null;
}

export interface SubscribeResponse {
  mode: "razorpay" | "mock";
  checkout_type: "order" | "subscription";
  already_active: boolean;
  subscription_id: string;
  razorpay_order_id: string | null;
  razorpay_subscription_id: string | null;
  razorpay_key_id: string | null;
  plan_id: string;
  amount_paise: number;
  currency: string;
}

export interface BillingMeResponse {
  plan: "free" | "pro";
  subscription_status: string;
  current_end: string | null;
  is_mock: boolean;
  razorpay_configured: boolean;
  usage: UsageSummary;
}
