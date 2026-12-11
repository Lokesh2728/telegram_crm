/** TypeScript definitions matching backend schemas & API models. */

export interface ApiResponse<T> {
  success: boolean;
  message: string;
  data: T;
}

export interface ApiErrorResponse {
  success: false;
  message: string;
  error_code: string;
  detail?: any;
}

export interface PaginationMeta {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
  skip?: number;
  limit?: number;
}

export interface PaginatedList<T> {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
  skip: number;
  limit: number;
  items: T[];
}

// Phase 1: Telegram Account
export interface TelegramAccountStatus {
  is_connected: boolean;
  is_authenticated: boolean;
  session_available: boolean;
  telegram_user_id?: number | null;
  first_name?: string | null;
  username?: string | null;
  phone_number: string;
  auth_status: string;
  last_connected_at?: string | null;
}

export interface TelegramAccountListItem {
  id: number;
  telegram_user_id?: number | null;
  phone_number: string;
  username?: string | null;
  first_name?: string | null;
  last_name?: string | null;
  auth_status: string;
  is_active: boolean;
  last_connected_at?: string | null;
  created_at: string;
}

// Phase 2: Channel
export interface ChannelItem {
  id: number;
  telegram_channel_id: number;
  title: string;
  username?: string | null;
  channel_type: "broadcast" | "supergroup" | "group";
  role: "creator" | "administrator" | "member";
  is_creator: boolean;
  can_invite_users: boolean;
  can_post_messages: boolean;
  can_edit_messages: boolean;
  can_delete_messages: boolean;
  can_restrict_members: boolean;
  member_count?: number | null;
  is_active: boolean;
  created_at: string;
}

// Phase 3 & 4: Join Requests
export interface JoinRequestItem {
  id: number;
  channel_id: number;
  telegram_user_id: number;
  first_name: string;
  last_name?: string | null;
  username?: string | null;
  phone_number?: string | null;
  bio?: string | null;
  is_bot: boolean;
  is_premium: boolean;
  invite_link?: string | null;
  status: "pending" | "approved" | "declined";
  requested_at: string;
  created_at: string;
}

export interface JoinRequestSummary {
  channel_id: number;
  channel_title: string;
  pending_count: number;
  approved_count: number;
  declined_count: number;
  total_count: number;
}

export interface BatchActionResult {
  channel_id: number;
  action: string;
  total_requested: number;
  successful_count: number;
  failed_count: number;
  results: Array<{
    telegram_user_id: number;
    success: boolean;
    status: string;
    error?: string | null;
  }>;
}

// Phase 5: Posts & Analytics
export interface PostItem {
  id: number;
  channel_id: number;
  telegram_message_id: number;
  message_text?: string | null;
  media_type?: string | null;
  media_mime_type?: string | null;
  media_file_size?: number | null;
  views_count: number;
  forwards_count: number;
  replies_count: number;
  reactions_count: number;
  reactions_breakdown?: Record<string, number> | null;
  post_author?: string | null;
  is_pinned: boolean;
  edit_date?: string | null;
  posted_at: string;
  created_at: string;
}

export interface ChannelPostStats {
  channel_id: number;
  channel_title: string;
  total_posts: number;
  total_views: number;
  total_forwards: number;
  total_reactions: number;
  avg_views_per_post: number;
}

// Phase 6: Meta Ads & Attribution
export interface MetaActionMetricItem {
  action_type: string;
  label: string;
  value: number;
  cost_per_action: number;
  source: "actions" | "conversions" | "cost_per_action_type" | "telegram" | "manual";
}

export interface MetaCampaignItem {
  id: number;
  ad_account_pk?: number | null;
  ad_account_id: string;
  campaign_id: string;
  name: string;
  status: string;
  effective_status?: string | null;
  objective?: string | null;
  associated_channel_id?: number | null;
  associated_channel_title?: string | null;
  associated_invite_link?: string | null;
  adsets_count?: number;
  ads_count?: number;
  child_mapped_count?: number;
  spend: number;
  currency: string;
  impressions: number;
  reach?: number;
  frequency?: number;
  clicks: number;
  inline_link_clicks?: number;
  outbound_clicks?: number;
  ctr?: number;
  cpc: number;
  cpm: number;
  result_mode?: "auto" | "meta_event" | "telegram_metric" | "manual" | "formula";
  result_event_name?: string | null;
  result_formula_events?: string[];
  manual_results_count?: number | null;
  manual_result_label?: string | null;
  last_synced_at?: string | null;
}

export interface MetaAttributionReport {
  entity_type?: "campaign" | "adset" | "ad";
  entity_id?: string | null;
  entity_name?: string | null;
  adset_id?: string | null;
  adset_name?: string | null;
  ad_id?: string | null;
  ad_name?: string | null;
  mapping_source?: "ad" | "adset" | "campaign" | "unmapped";
  direct_channel_id?: number | null;
  direct_invite_link?: string | null;
  child_mapped_count?: number;
  campaign_id: string;
  campaign_name: string;
  ad_account_id: string;
  currency: string;
  objective?: string | null;
  total_spend: number;
  total_impressions: number;
  total_reach: number;
  frequency: number;
  total_clicks: number;
  inline_link_clicks: number;
  outbound_clicks: number;
  ctr_pct: number;
  channel_id?: number | null;
  channel_title?: string | null;
  invite_link?: string | null;
  total_join_requests: number;
  total_approved_members: number;
  total_pending_requests: number;
  cost_per_pending_request: number;
  cost_per_join: number;
  cost_per_approved_member: number;
  click_to_join_rate_pct: number;
  result_mode: "auto" | "meta_event" | "telegram_metric" | "manual" | "formula";
  result_event_name?: string | null;
  result_formula_events: string[];
  manual_results_count?: number | null;
  manual_result_label?: string | null;
  primary_results: number;
  primary_result_label: string;
  cost_per_result: number;
  is_live_data: boolean;
  date_start?: string | null;
  date_stop?: string | null;
  events_breakdown: MetaActionMetricItem[];
}

export interface MetaAdAccountItem {
  id: number;
  account_id: string;
  raw_account_id?: string | null;
  name: string;
  account_status?: number | null;
  currency: string;
  timezone_name?: string | null;
  amount_spent: number;
  balance: number;
  is_active: boolean;
  sync_status: string;
  last_sync_error?: string | null;
  last_synced_at?: string | null;
  campaigns_count: number;
  adsets_count: number;
  ads_count: number;
}

export interface MetaAdSetItem {
  id: number;
  adset_id: string;
  ad_account_id: string;
  campaign_id: string;
  campaign_name?: string | null;
  name: string;
  status: string;
  effective_status?: string | null;
  optimization_goal?: string | null;
  daily_budget?: number | null;
  lifetime_budget?: number | null;
  associated_channel_id?: number | null;
  associated_channel_title?: string | null;
  associated_invite_link?: string | null;
  effective_channel_id?: number | null;
  effective_channel_title?: string | null;
  effective_invite_link?: string | null;
  mapping_source: "ad" | "adset" | "campaign" | "unmapped";
  spend: number;
  currency: string;
  impressions: number;
  reach: number;
  clicks: number;
  ctr: number;
  cpc: number;
  cpm: number;
  ads_count: number;
  last_synced_at?: string | null;
}

export interface MetaAdItem {
  id: number;
  ad_id: string;
  ad_account_id: string;
  campaign_id: string;
  campaign_name?: string | null;
  adset_id: string;
  adset_name?: string | null;
  name: string;
  status: string;
  effective_status?: string | null;
  creative_id?: string | null;
  associated_channel_id?: number | null;
  associated_channel_title?: string | null;
  associated_invite_link?: string | null;
  effective_channel_id?: number | null;
  effective_channel_title?: string | null;
  effective_invite_link?: string | null;
  mapping_source: "ad" | "adset" | "campaign" | "unmapped";
  spend: number;
  currency: string;
  impressions: number;
  reach: number;
  clicks: number;
  ctr: number;
  cpc: number;
  cpm: number;
  last_synced_at?: string | null;
}

export interface MetaSyncLogItem {
  id: number;
  status: string;
  trigger_source: string;
  ad_account_id?: string | null;
  accounts_discovered: number;
  accounts_synced: number;
  campaigns_synced: number;
  adsets_synced: number;
  ads_synced: number;
  errors_count: number;
  error_summary?: string | null;
  started_at: string;
  completed_at?: string | null;
  duration_seconds?: number | null;
}

export interface MetaSyncStatusResponse {
  latest_sync?: MetaSyncLogItem | null;
  recent_logs: MetaSyncLogItem[];
  total_accounts: number;
  total_campaigns: number;
  total_adsets: number;
  total_ads: number;
}

export interface MetaFullSyncResponse {
  sync_log_id: number;
  status: string;
  accounts_discovered: number;
  accounts_synced: number;
  campaigns_synced: number;
  adsets_synced: number;
  ads_synced: number;
  errors_count: number;
  error_summary?: string | null;
  duration_seconds: number;
  accounts: MetaAdAccountItem[];
}

export interface MetaAttributionSummary {
  total_campaigns: number;
  currency: string;
  total_spend: number;
  total_impressions: number;
  total_reach: number;
  total_clicks: number;
  overall_ctr_pct: number;
  overall_cpc: number;
  overall_cpm: number;
  total_results: number;
  overall_cpr: number;
  total_join_requests: number;
  total_approved_members: number;
  total_pending_requests: number;
  overall_cost_per_pending?: number;
  overall_cpj: number;
  overall_cps: number;
  overall_conv_rate_pct: number;
}

export interface MetaAttributionListResponse extends PaginatedList<MetaAttributionReport> {
  summary?: MetaAttributionSummary | null;
}

// Phase 7: CRM
export interface CrmContactItem {
  id: number;
  telegram_user_id: number;
  first_name: string;
  last_name?: string | null;
  username?: string | null;
  phone_number?: string | null;
  bio?: string | null;
  is_premium: boolean;
  lifecycle_stage: "lead" | "join_requested" | "member" | "vip" | "churned";
  tags: string[];
  notes?: string | null;
  first_source_link?: string | null;
  associated_channel_id?: number | null;
  last_contacted_at?: string | null;
  created_at: string;
}

export interface CrmOutreachMessageItem {
  id: number;
  contact_id: number;
  telegram_user_id: number;
  message_text: string;
  status: string;
  error_message?: string | null;
  sent_at: string;
}

// Phase 8: Automation Jobs
export interface ScheduledJobItem {
  id: number;
  job_name: string;
  job_type: string;
  interval_seconds: number;
  is_enabled: boolean;
  status: "idle" | "running" | "failed" | "paused";
  last_run_at?: string | null;
  next_run_at?: string | null;
  total_runs: number;
  total_failures: number;
  last_run_duration_seconds?: number | null;
  last_error?: string | null;
  target_channel_id?: number | null;
  parameters?: any;
}



// Lifecycle & Churn Analytics
export interface ChannelLifecycleItem {
  channel_id: number;
  telegram_channel_id: number;
  channel_title: string;
  total_joined: number;
  current_members: number;
  total_left: number;
  active_leads: number;
  active_clients: number;
  churned_clients: number;
  retention_rate_pct: number;
  churn_rate_pct: number;
}

export interface GlobalLifecycleSummary {
  total_channels: number;
  total_joined_historical: number;
  total_current_active_members: number;
  total_left_channel: number;
  total_active_leads_pipeline: number;
  total_active_clients: number;
  total_joined_through_links?: number;
  total_pending_join_requests?: number;
  overall_retention_rate_pct: number;
  overall_churn_rate_pct: number;
  channels_breakdown: ChannelLifecycleItem[];
  recent_churn_events: Array<{
    user_id: number;
    date: string;
    action: string;
  }>;
}

// Dynamic Control Playground
export interface PlaygroundEvaluationResult {
  entity_type?: "campaign" | "adset" | "ad";
  entity_id?: string | null;
  entity_name?: string | null;
  campaign_id: string;
  campaign_name: string;
  channel_id: number;
  channel_title: string;
  date_start?: string | null;
  date_end?: string | null;
  is_live_data: boolean;
  currency: string;
  total_spend: number;
  total_impressions: number;
  total_reach: number;
  total_clicks: number;
  ctr_pct: number;
  cpc: number;
  cpm: number;
  primary_results: number;
  primary_result_label: string;
  cost_per_result: number;
  total_join_requests: number;
  total_pending_requests: number;
  total_approved_members: number;
  total_declined_requests: number;
  cost_per_pending_request: number;
  cost_per_join: number;
  cost_per_approved_member: number;
  click_to_join_rate_pct: number;
  evaluated_at: string;
  events_breakdown: MetaActionMetricItem[];
}

export interface PlaygroundSnapshotItem {
  id: number;
  title: string;
  notes?: string | null;
  campaign_id: string;
  campaign_name: string;
  channel_id?: number | null;
  channel_title: string;
  date_start?: string | null;
  date_end?: string | null;
  is_live_data: boolean;
  currency: string;
  total_spend: number;
  total_impressions: number;
  total_reach: number;
  total_clicks: number;
  ctr_pct: number;
  cpc: number;
  cpm: number;
  primary_results: number;
  primary_result_label: string;
  cost_per_result: number;
  total_join_requests: number;
  total_pending_requests: number;
  total_approved_members: number;
  total_declined_requests: number;
  cost_per_pending_request: number;
  cost_per_join: number;
  cost_per_approved_member: number;
  click_to_join_rate_pct: number;
  created_at: string;
}

export type PlaygroundSnapshotListResponse = PaginatedList<PlaygroundSnapshotItem>;
