export interface GroupMedianMetrics {
  posts_all: number;
  own_posts: number;
  evidence_tier: string;
  med_reach: number | null;
  q1_reach: number | null;
  q3_reach: number | null;
  med_views: number | null;
  med_likes: number | null;
  med_comments: number | null;
  med_shares: number | null;
  med_saved: number | null;
  med_reposts: number | null;
  med_er_reach_pct: number | null;
  q1_er_reach_pct: number | null;
  q3_er_reach_pct: number | null;
  iqr_er_reach_pct: number | null;
  eb_er_reach_pct: number | null;
  shrinkage_b: number | null;
  med_er_follower_pct: number | null;
  med_sends_per_reach_pct: number | null;
  med_save_rate_pct: number | null;
  med_seo_score: number | null;
}

export interface PillarMetric extends GroupMedianMetrics {
  pillar: string;
  label: string;
  real_share_pct: number;
  target_share_pct: number;
  delta_share_pct: number;
}

export interface ModalityMetric extends GroupMedianMetrics {
  fishing_modality: string;
}

export interface FormatMetric extends GroupMedianMetrics {
  format_key: string;
  media_product_type: string;
  media_type: string;
}

export interface CollabGroupSummary {
  posts: number;
  med_likes: number;
  med_comments: number;
  med_public_eng: number;
}

export interface CollabComparison {
  solo: CollabGroupSummary;
  collab: CollabGroupSummary;
  multiplier_public_eng: number | null;
  multiplier_likes: number | null;
}

export interface ReelsSummary {
  count: number;
  median_skip_rate: number | null;
  q1_skip_rate: number | null;
  q3_skip_rate: number | null;
  last10_median_skip_rate: number | null;
  median_watch_time_ms: number | null;
  median_watch_sec: number;
  q1_watch_sec: number | null;
  q3_watch_sec: number | null;
  median_replay_ratio: number | null;
  pct_below_60: number;
  pct_elite_50: number;
  pct_watch_above_8_5s: number;
  paid_or_cross_views_total: number;
  posts_with_extra_views: number;
}

export interface ReelQuadrantTag {
  code: string;
  label: string;
  action: string;
}

export interface ReelQuadrantSummary {
  code: string;
  label: string;
  action: string;
  count: number;
  share_pct: number;
}

export interface MannWhitneyResult {
  valid: boolean;
  n_a: number;
  n_b: number;
  median_a: number | null;
  median_b: number | null;
  iqr_a?: [number, number];
  iqr_b?: [number, number];
  ratio: number | null;
  ci95_ratio_low: number | null;
  ci95_ratio_high: number | null;
  u_stat: number | null;
  p_value: number | null;
  significant_05: boolean;
}

export interface KruskalWallisResult {
  valid: boolean;
  tested_groups: string[];
  h_stat: number | null;
  p_value: number | null;
  significant_05: boolean;
}

export interface ConfounderFactor {
  key: string;
  label: string;
  ols_net_lift_pct: number;
  ols_multiplier: number;
  ols_p_value: number;
  q50_net_lift_pct: number;
  q50_multiplier: number;
  q50_p_value: number;
  significant_05: boolean;
}

export interface ConfounderRegressionResult {
  valid: boolean;
  n_mature: number;
  r2_ols?: number;
  factors: ConfounderFactor[];
}

export interface StatisticalValidation {
  collab_mann_whitney: MannWhitneyResult;
  format_kruskal_wallis: KruskalWallisResult;
  pillar_kruskal_wallis: KruskalWallisResult;
  confounder_regression: ConfounderRegressionResult;
}

export interface MaturitySummary {
  total_posts: number;
  mature_posts: number;
  immature_excluded_lt_48h: number;
  cohorts: { label: string; count: number }[];
}

export interface MediaItem {
  ig_media_id: string;
  owner_username: string | null;
  is_external_collab: boolean;
  media_type: string | null;
  media_product_type: string | null;
  published_at_brt: string | null;
  media_audio_type: string | null;
  hashtag_count: number;
  is_shared_to_feed: boolean | null;
  carousel_children_count: number | null;
  boost_eligible: boolean | null;
  seo_score: number;
  editorial_pillar: string;
  fishing_modality: string;
  caption_preview: string;
  caption_length?: number;
  has_question_prompt?: boolean;
  generic_hashtags_count?: number;
  permalink: string | null;
  cohort_label: string | null;
  post_age_days: number;
  is_mature: boolean;
  views: number | null;
  total_views: number | null;
  paid_views: number;
  reach: number | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  saved: number | null;
  reposts: number | null;
  follows: number | null;
  profile_visits: number | null;
  public_engagement: number;
  er_reach_pct: number | null;
  er_follower_pct: number | null;
  er_follower_calibrated_pct: number | null;
  sends_per_reach_pct: number | null;
  save_rate_pct: number | null;
  likes_per_reach_pct: number | null;
  follow_efficiency_pct: number | null;
  reels_avg_watch_time_ms: number | null;
  avg_watch_sec: number | null;
  reels_skip_rate: number | null;
  replay_ratio: number | null;
  quadrant: ReelQuadrantTag | null;
}

export interface FormatBreakoutItem {
  format_key: string;
  label: string;
  n_posts: number;
  med_reach: number | null;
  breakout_count: number;
  breakout_rate_pct: number;
  reach_rate_of_followers_pct: number | null;
  benchmark_reach_rate_pct: number;
  med_save_rate_pct: number | null;
  med_er_reach_pct: number | null;
}

export interface FormatBreakoutAnalysis {
  account_tier: string;
  own_median_reach: number;
  breakout_threshold_reach: number;
  formats: FormatBreakoutItem[];
}

export interface CarouselDepthBand {
  band: string;
  n_posts: number;
  med_reach: number | null;
  med_save_rate_pct: number | null;
  med_er_reach_pct: number | null;
  breakout_rate_pct: number;
}

export interface CaptionEngagementSignals {
  with_prompt_count: number;
  without_prompt_count: number;
  med_comments_with_prompt: number | null;
  med_comments_without_prompt: number | null;
  prompt_comment_multiplier: number | null;
  deep_caption_400_plus_count: number;
  deep_caption_med_reach: number | null;
  short_caption_med_reach: number | null;
  generic_hashtags_posts_count: number;
}

export interface EditorialResponse {
  maturity_summary: MaturitySummary;
  pillars_vs_target: PillarMetric[];
  modalities: ModalityMetric[];
  formats: FormatMetric[];
  format_breakout_analysis?: FormatBreakoutAnalysis;
  carousel_depth_analysis?: CarouselDepthBand[];
  caption_engagement_signals?: CaptionEngagementSignals;
  collab_comparison: CollabComparison;
  statistical_validation: StatisticalValidation;
  reels_summary: ReelsSummary;
  reel_quadrants_summary: ReelQuadrantSummary[];
  q2_reedit_queue: MediaItem[];
  reels: MediaItem[];
  media_catalog: MediaItem[];
}

export interface ComplianceSummary {
  total_alerts: number;
  hashtag_alerts: number;
  music_alerts: number;
  own_music_alerts: number;
  collab_hashtag_alerts: number;
}

export interface ComplianceAlert {
  ig_media_id: string;
  published_at_brt: string | null;
  media_product_type: string | null;
  is_external_collab: boolean;
  hashtag_count: number;
  media_audio_type: string | null;
  seo_score: number;
  boost_eligible: boolean | null;
  editorial_pillar: string | null;
  fishing_modality: string | null;
  permalink: string | null;
  reasons: string[];
}

export interface GovernanceCadenceItem {
  frequency: string;
  indicator: string;
  target: string;
  action: string;
}

export interface ComplianceResponse {
  summary: ComplianceSummary;
  alerts: ComplianceAlert[];
  governance_cadence?: GovernanceCadenceItem[];
  insights_markdown: string;
  insights_updated_at: string | null;
}
