export interface StoriesSummary {
  total_stories: number;
  median_reach: number | null;
  median_views: number | null;
  weighted_reply_rate_pct: number;
  active_reply_share_pct: number;
  stories_with_replies: number;
  best_duration_bucket: string | null;
  best_hour_brt: string | null;
  best_hour_reply_pct: number | null;
}

export interface StoryNavigationBreakdown {
  api_stories_with_nav: number;
  tap_forward: number;
  tap_back: number;
  tap_exit: number;
  swipe_forward: number;
  tap_back_rate_pct: number | null;
  tap_exit_rate_pct: number | null;
  swipe_forward_rate_pct: number | null;
}

export interface StoryDurationBucket {
  bucket: string;
  stories: number;
  med_reach: number;
  mean_reply_pct: number;
  weighted_reply_pct: number;
  active_reply_share_pct: number;
  med_sticker_pct: number | null;
  med_link_pct: number | null;
}

export interface StoryHourBucket {
  hour_brt: number;
  hour_label: string;
  stories: number;
  med_reach: number;
  mean_reply_pct: number;
  weighted_reply_pct: number;
  med_sticker_pct: number | null;
}
