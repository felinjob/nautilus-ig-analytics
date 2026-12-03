export interface DecisionMatrixItem {
  id: string;
  objective: string;
  kpi_label: string;
  current_value: string;
  benchmark: string;
  status: "green" | "amber" | "red";
  diagnosis: string;
  action: string;
}

export interface ProfileSeoCheck {
  id: string;
  label: string;
  passed: boolean;
  current: string;
}

export interface ProfileSeoAudit {
  score_pct: number;
  passed_count: number;
  total_checks: number;
  recommended_name: string;
  recommended_bio: string;
  checks: ProfileSeoCheck[];
}

export interface CaptionSeoSummary {
  median_seo_score: number;
  posts_excellent_75_plus: number;
  posts_weak_below_50: number;
  total_own_posts: number;
}

export interface CadenceSummary {
  posts_last_90d: number;
  posts_per_week: number;
  target_min: number;
  target_max: number;
  market_median_rival_iq: number;
}

export interface MonthlyRadarEntry {
  month: number;
  month_name: string;
  quarter: string;
  tournaments: string[];
  oceanography: string;
  defesos: string[];
  priority_pautas: string[];
}

export interface TournamentPlaybookStep {
  phase: string;
  title: string;
  format: string;
  goal: string;
}

export interface SeasonalRadar {
  current_month: MonthlyRadarEntry;
  next_month: MonthlyRadarEntry;
  full_calendar: MonthlyRadarEntry[];
  tournament_10d_playbook: TournamentPlaybookStep[];
}

export interface CompetitorBenchmark {
  username: string;
  display_name: string | null;
  peer_group: string;
  followers_count: number | null;
  media_count: number | null;
  sampled_posts: number;
  posts_per_week: number | null;
  median_likes: number;
  median_comments: number;
  median_public_eng: number;
  er_follower_pct: number | null;
  reels_share_pct: number;
  carousel_share_pct: number;
  image_share_pct: number;
  updated_at: string | null;
}

export interface DmAttributionTemplate {
  channel: string;
  url: string;
}

export interface FrozenBaselineRow {
  format_key: string;
  label: string;
  window_used: string;
  n_posts: number;
  evidence_tier: string;
  med_views: number | null;
  med_reach: number | null;
  iqr_reach: [number | null, number | null];
  med_er_reach_pct: number | null;
  med_sends_pct: number | null;
  med_save_pct: number | null;
  med_skip_rate: number | null;
  med_watch_sec: number | null;
}

export interface AccountTierFormatComparison {
  format: string;
  own_reach_rate_pct: number | null;
  benchmark_reach_rate_pct: number;
  n_posts: number;
}

export interface AccountTierBenchmark {
  tier: string;
  followers_count: number;
  recommended_mix: string;
  implication: string;
  avg_skip_rate_benchmark_pct: number;
  own_skip_rate_pct: number;
  formats: AccountTierFormatComparison[];
}

export interface StrategyResponse {
  decision_matrix: DecisionMatrixItem[];
  account_tier_benchmark?: AccountTierBenchmark;
  frozen_baseline_90d: FrozenBaselineRow[];
  profile_seo: ProfileSeoAudit;
  caption_seo_summary: CaptionSeoSummary;
  cadence_summary: CadenceSummary;
  seasonal_radar: SeasonalRadar;
  competitor_benchmarks: CompetitorBenchmark[];
  dm_attribution_templates: DmAttributionTemplate[];
}
