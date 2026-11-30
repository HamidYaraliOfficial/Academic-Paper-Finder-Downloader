// Core TypeScript interfaces mirroring the backend schemas.
// Keep these in sync with backend/app/schemas/*.

export type ReferenceStatus =
  | 'pending'
  | 'extracted'
  | 'needs_review'
  | 'searching'
  | 'found'
  | 'downloading'
  | 'downloaded'
  | 'already_exists'
  | 'paywalled'
  | 'not_found'
  | 'metadata_only'
  | 'failed'
  | 'duplicate';

export type DownloadStatus =
  | 'queued'
  | 'in_progress'
  | 'paused'
  | 'completed'
  | 'failed'
  | 'cancelled'
  | 'retrying';

export type PreferredVersion =
  | 'published'
  | 'accepted_manuscript'
  | 'preprint'
  | 'best_available'
  | 'ask';

export type FolderOrganizationMode =
  | 'flat'
  | 'by_year'
  | 'by_topic'
  | 'by_journal'
  | 'by_author'
  | 'by_session';

export type ProviderConnectionStatus =
  | 'working'
  | 'rate_limited'
  | 'auth_required'
  | 'unavailable'
  | 'disabled'
  | 'config_incomplete';

export interface Project {
  id: string;
  name: string;
  description?: string | null;
  output_directory: string;
  created_at: string;
  updated_at: string;
  reference_count?: number;
  downloaded_count?: number;
  failed_count?: number;
  // Optional project-creation metadata accepted (and gracefully ignored if
  // unsupported) by the backend when creating a new project.
  preferred_version?: string;
  selected_providers?: string[];
}

export interface Reference {
  id: string;
  project_id: string;
  title: string;
  original_reference?: string | null;
  normalized_reference?: string | null;
  authors?: string[];
  first_author?: string | null;
  year?: number | null;
  journal?: string | null;
  doi?: string | null;
  isbn?: string | null;
  issn?: string | null;
  url?: string | null;
  matching_confidence?: number | null;
  sources_checked?: number;
  download_available?: boolean;
  status: ReferenceStatus;
  created_at?: string;
  updated_at?: string;
}

export interface SearchResult {
  id: string;
  reference_id: string;
  provider_id: string;
  provider_name?: string;
  title: string;
  url?: string | null;
  pdf_url?: string | null;
  access_type?: string | null;
  version?: PreferredVersion | string | null;
  license?: string | null;
  confidence: number;
  discovered_at: string;
}

export interface DownloadItem {
  id: string;
  reference_id: string;
  reference_title?: string;
  provider_name?: string;
  file_path?: string | null;
  source_url?: string | null;
  file_size?: number | null;
  downloaded_bytes?: number | null;
  speed_bps?: number | null;
  checksum?: string | null;
  status: DownloadStatus;
  progress_pct?: number;
  retry_count?: number;
  eta_seconds?: number | null;
  started_at?: string | null;
  completed_at?: string | null;
  error_message?: string | null;
  error_code?: string | null;
}

export interface Provider {
  id: string;
  name: string;
  slug: string;
  enabled: boolean;
  status: ProviderConnectionStatus;
  last_checked?: string | null;
  records_discovered?: number;
  successful_downloads?: number;
  configuration?: Record<string, unknown>;
  requires_api_key?: boolean;
  is_custom?: boolean;
}

export interface CustomProviderInput {
  name: string;
  base_url: string;
  search_endpoint: string;
  auth_type: 'none' | 'api_key' | 'bearer' | 'basic';
  auth_value?: string;
  timeout_seconds: number;
  rate_limit_per_minute?: number;
}

export interface Settings {
  language: 'fa' | 'en';
  theme: 'light' | 'dark';
  download_location: string;
  filename_template: string;
  folder_organization: FolderOrganizationMode;
  max_concurrent_downloads: number;
  request_timeout_seconds: number;
  retry_count: number;
  max_file_size_mb: number;
  preferred_version: PreferredVersion;
  provider_priority: string[];
  enabled_providers: string[];
  cache_duration_minutes: number;
  log_level: 'DEBUG' | 'INFO' | 'WARNING' | 'ERROR';
  default_report_format: 'xlsx' | 'csv' | 'pdf' | 'html' | 'json' | 'txt';
  default_citation_style: 'apa' | 'ieee' | 'vancouver' | 'chicago' | 'harvard' | 'mla';
  auto_resume: boolean;
  manual_review_threshold: number;
  custom_api_credentials?: Record<string, string>;
}

export interface ReportSummary {
  project_id?: string;
  total_references: number;
  successfully_downloaded: number;
  already_existed: number;
  paywalled: number;
  not_found: number;
  requires_review: number;
  download_failed: number;
  duplicates: number;
  metadata_only: number;
  overall_retrieval_percentage: number;
  sources_queried: number;
  total_processing_time_seconds?: number | null;
  total_downloaded_bytes: number;
  total_downloaded_size_bytes?: number;
  by_year?: Record<string, number>;
  by_repository?: Record<string, number>;
  by_failure_reason?: Record<string, number>;
  by_topic?: Record<string, number>;
  daily_activity?: { date: string; count: number }[];
}

export interface LocalLibraryItem {
  id: string;
  title: string;
  authors?: string[];
  doi?: string | null;
  year?: number | null;
  journal?: string | null;
  tags?: string[];
  favorite?: boolean;
  file_path: string;
  file_size?: number | null;
}

export interface ApiErrorShape {
  status: number;
  message: string;
  code?: string;
  notReady?: boolean;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
