export interface AccountSnapshot {
  ig_user_id: string;
  username: string | null;
  name: string | null;
  biography: string | null;
  website: string | null;
  followers_count: number | null;
  follows_count: number | null;
  media_count: number | null;
  updated_at: string | null;
}

export interface DailySeriesPoint {
  date_key: number;
  full_date: string | null;
  is_weekend: boolean;
  icrj_tournament_flag: boolean;
  defeso_alert_flag: boolean;
  reach: number;
  follows: number | null;
  stl_expected_reach?: number;
  modified_z_score?: number;
  anomaly_type?: "spike" | "drop" | "normal";
}

export interface AnomalyDay {
  date_key: number;
  full_date: string | null;
  reach: number;
  expected_reach: number;
  modified_z_score: number;
  anomaly_type: "spike" | "drop";
}

export interface AnomaliesSummary {
  spikes_count: number;
  drops_count: number;
  mad_valid: boolean;
  threshold: number;
  anomalous_days: AnomalyDay[];
}

export interface OnlineHourPoint {
  hour_brt: number;
  hour_label: string;
  avg_online_followers: number;
  days_sampled: number;
}

export interface WindowSnapshot {
  date_key: number;
  full_date: string | null;
  window_days: number;
  reach: number;
  views: number;
  accounts_engaged: number;
  total_interactions: number;
  follows: number;
  unfollows: number;
  delta_followers: number;
  profile_links_taps: number;
  reach_follower: number;
  reach_non_follower: number;
  non_follower_share_pct: number;
  bio_tap_rate_pct: number;
  reach_reels: number;
  reach_carousel: number;
  reach_post: number;
  reach_story: number;
  views_reels: number;
  views_carousel: number;
  views_post: number;
  views_story: number;
}

export interface Summary90d {
  total_reach: number;
  reach_non_additive_note: string;
  median_window_30d_reach: number | null;
  total_views: number;
  total_accounts_engaged: number;
  total_follows: number;
  total_unfollows: number;
  total_delta_followers: number;
  annualized_growth_pct: number;
  total_bio_taps: number;
  total_reach_follower: number;
  total_reach_non_follower: number;
  non_follower_share_pct: number;
  bio_tap_rate_pct: number;
  median_daily_reach: number | null;
  peak_online_hour_brt: string | null;
  peak_online_followers: number | null;
}

export interface SurfaceBreakdown {
  views_reels: number;
  views_story: number;
  views_carousel: number;
  views_post: number;
  reach_reels: number;
  reach_story: number;
  reach_carousel: number;
  reach_post: number;
}

export interface DemographicBucket {
  label: string;
  count: number;
  share_pct?: number;
}

export interface DemographicsData {
  week_key: string | null;
  age: DemographicBucket[];
  gender: DemographicBucket[];
  top_cities: DemographicBucket[];
  top_countries: DemographicBucket[];
}

export interface OverviewResponse {
  account: AccountSnapshot | null;
  summary_90d: Summary90d;
  surface_breakdown: SurfaceBreakdown;
  snapshots: WindowSnapshot[];
  daily_series: DailySeriesPoint[];
  anomalies: AnomaliesSummary;
  online_hours: OnlineHourPoint[];
  demographics: DemographicsData;
  engaged_demographics: DemographicsData;
}
