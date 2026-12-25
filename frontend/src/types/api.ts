export interface User {
  id: string;
  email: string;
  display_name: string;
  created_at: string;
}

export interface Entitlements {
  interactive_architecture?: boolean;
  mock_interviews?: boolean;
  placement_mode?: boolean;
  codebase_audit?: boolean;
  pdf_export?: boolean;
  full_roadmap?: boolean;
  advanced_analytics?: boolean;
  deep_debug?: boolean;
}

export interface UsageSummary {
  plan: "free" | "pro";
  repos_this_month: number;
  repos_limit: number;
  sandbox_runs_today: number;
  sandbox_runs_limit: number | null;
  debug_runs_today?: number;
  debug_runs_limit?: number | null;
  questions_limit_per_repo?: number | null;
  mock_interviews_completed?: number;
  entitlements?: Entitlements;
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
  billing_interval: "monthly" | "yearly";
  already_active: boolean;
  subscription_id: string;
  razorpay_order_id: string | null;
  razorpay_subscription_id: string | null;
  razorpay_key_id: string | null;
  plan_id: string;
  amount_paise: number;
  currency: string;
}

export interface PlanPricingItem {
  id: "free" | "pro_monthly" | "pro_yearly";
  name: string;
  price_inr: number;
  amount_paise: number;
  interval: "month" | "year";
  repos_per_month: number;
  description: string;
  badge: string | null;
}

export interface BillingMeResponse {
  plan: "free" | "pro";
  billing_interval: string;
  subscription_status: string;
  current_end: string | null;
  is_mock: boolean;
  razorpay_configured: boolean;
  payments_enabled: boolean;
  mock_billing_enabled: boolean;
  plans: PlanPricingItem[];
  usage: UsageSummary;
}

export interface ArchNode {
  id: string;
  label: string;
  layer: "frontend" | "backend" | "api" | "database" | "middleware" | "service" | "config" | "test" | "external" | "module";
  path: string | null;
  language: string | null;
  lines: number;
  symbols: string[];
  imports: string[];
  imported_by: string[];
  routes: string[];
  features: string[];
  description: string;
}

export interface ArchEdge {
  id: string;
  source: string;
  target: string;
  kind: string;
  label: string | null;
}

export interface ArchitectureMapResponse {
  repo_id: string;
  repo_title: string;
  is_locked: boolean;
  summary_flow: string;
  nodes: ArchNode[];
  edges: ArchEdge[];
  api_routes: { method: string; path: string; file: string }[];
  db_entities: { name: string; file: string }[];
  dependencies: { name: string; version: string; ecosystem: string; kind: string }[];
  metrics: Record<string, unknown>;
}

export interface MockTurn {
  id: string;
  order: number;
  topic: string;
  source_file: string | null;
  question: string;
  follow_up_question: string | null;
  user_answer: string | null;
  follow_up_answer: string | null;
  score: number | null;
  rubric: Record<string, number>;
  feedback: string | null;
  model_answer: string | null;
  answered_at: string | null;
}

export interface MockInterview {
  id: string;
  repo_id: string;
  repo_title: string;
  difficulty: "easy" | "medium" | "hard";
  focus: string;
  total_questions: number;
  current_index: number;
  status: "in_progress" | "completed";
  overall_score: number | null;
  strengths: string[];
  weak_areas: string[];
  summary_feedback: string | null;
  ai_mode: string;
  created_at: string;
  completed_at: string | null;
  turns: MockTurn[];
}

export interface MockInterviewListItem {
  id: string;
  repo_id: string;
  difficulty: string;
  focus: string;
  total_questions: number;
  status: string;
  overall_score: number | null;
  ai_mode: string;
  created_at: string;
  completed_at: string | null;
}

export interface DebugSession {
  id: string;
  repo_id: string | null;
  language: string;
  error_message: string;
  code_snippet: string;
  root_cause: string;
  explanation: string;
  suggested_code: string;
  prevention_tips: string[];
  severity: "critical" | "high" | "medium" | "low";
  ai_mode: string;
  created_at: string;
  runs_used_today: number | null;
  daily_limit: number | null;
}

export interface AuditFinding {
  id: string;
  category: "security" | "quality" | "performance" | "maintainability" | "tech_debt";
  severity: "critical" | "high" | "medium" | "low";
  title: string;
  description: string;
  file: string | null;
  line: number | null;
  recommendation: string;
  snippet: string | null;
}

export interface CodebaseAudit {
  id: string;
  repo_id: string;
  repo_title: string;
  overall_score: number;
  security_score: number;
  quality_score: number;
  performance_score: number;
  maintainability_score: number;
  tech_debt_score: number;
  summary: string;
  findings: AuditFinding[];
  metrics: Record<string, unknown>;
  ai_mode: string;
  created_at: string;
}

export interface RoadmapTask {
  id: string;
  day_number: number;
  order_index: number;
  title: string;
  description: string;
  task_type: string;
  estimated_minutes: number;
  related_files: string[];
  linked_exercise_id: string | null;
  completed: boolean;
  completed_at: string | null;
}

export interface LearningRoadmap {
  id: string;
  repo_id: string;
  repo_title: string;
  target_days: number;
  experience_level: string;
  title: string;
  summary: string;
  is_locked: boolean;
  total_tasks: number;
  completed_tasks: number;
  progress_percent: number;
  ai_mode: string;
  created_at: string;
  tasks: RoadmapTask[];
}

export interface PlacementPlan {
  id: string;
  repo_id: string;
  repo_title: string;
  target_role: string;
  readiness_score: number;
  readiness_breakdown: Record<string, number>;
  elevator_pitch_60s: string;
  elevator_pitch_2m: string;
  resume_bullets: string[];
  coding_challenges: { title: string; difficulty: string; prompt: string; skills?: string[] }[];
  interview_checklist: { item: string; category: string; priority: string }[];
  weak_areas: string[];
  ai_mode: string;
  updated_at: string;
}

export interface AnalyticsOverview {
  plan: "free" | "pro";
  is_locked: boolean;
  total_repos: number;
  ready_repos: number;
  completed_exercises: number;
  total_exercises: number;
  sandbox_attempts: number;
  sandbox_pass_rate: number;
  debug_sessions_count: number;
  roadmap_tasks_completed: number;
  roadmap_tasks_total: number;
  mock_interviews_completed: number;
  average_interview_score: number | null;
  latest_interview_score: number | null;
  overall_readiness_score: number;
  interview_history: { id: string; repo_id: string; repo_title: string; difficulty: string; score: number; date: string }[];
  topic_mastery: { topic: string; average_score: number; attempts: number }[];
  weak_areas: { topic: string; score: number; action: string }[];
  repo_readiness: { repo_id: string; repo_title: string; readiness_score: number; breakdown: Record<string, number> }[];
  recommendations: string[];
}
