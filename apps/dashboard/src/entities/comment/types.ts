import type {
  StoriesSummary,
  StoryDurationBucket,
  StoryHourBucket,
  StoryNavigationBreakdown,
} from "@/entities/story/types";

export interface CommentsSummary {
  total_comments: number;
  lgpd_anonymized: boolean;
  pii_scrubbed_count: number;
  friend_mentions_scrubbed_count: number;
}

export interface CommentIntentItem {
  intent: string;
  count: number;
  share_pct: number;
}

export interface IntentByPillarRow {
  editorial_pillar: string;
  label: string;
  Elogio_Torcida: number;
  Especie_Tecnica: number;
  Duvida_Regulamento_Inscricao: number;
  Marcacao_Amigos: number;
  Outros: number;
}

export interface TermFreq {
  term: string;
  count: number;
}

export interface BigramFreq {
  bigram: string;
  count: number;
}

export interface StoriesCommentsResponse {
  stories_summary: StoriesSummary;
  story_navigation_breakdown: StoryNavigationBreakdown;
  stories_by_duration: StoryDurationBucket[];
  stories_by_hour: StoryHourBucket[];
  comments_summary: CommentsSummary;
  comment_intents: CommentIntentItem[];
  intent_by_pillar: IntentByPillarRow[];
  top_terms: TermFreq[];
  top_bigrams: BigramFreq[];
}
