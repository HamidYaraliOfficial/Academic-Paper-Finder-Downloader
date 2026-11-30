import axios, { AxiosError, type AxiosInstance } from 'axios';
import type {
  CustomProviderInput,
  DownloadItem,
  LocalLibraryItem,
  Paginated,
  Project,
  Provider,
  Reference,
  ReportSummary,
  SearchResult,
  Settings,
} from '@/types';

export const TOAST_EVENT = 'app:toast';

export interface ToastPayload {
  type: 'success' | 'error' | 'info' | 'warning';
  message: string;
  detail?: string;
}

function emitToast(payload: ToastPayload) {
  window.dispatchEvent(new CustomEvent<ToastPayload>(TOAST_EVENT, { detail: payload }));
}

const http: AxiosInstance = axios.create({
  baseURL: '/api',
  timeout: 30000,
});

/**
 * Central error handler. The backend is being built in parallel, so any
 * endpoint may still answer 404 (route not wired yet) or 501 (not
 * implemented). We never let that crash the UI — we surface a toast and
 * resolve with `null`/empty data so pages can render an empty state.
 */
function describeError(error: unknown): { status: number; message: string; notReady: boolean } {
  if (axios.isAxiosError(error)) {
    const err = error as AxiosError<{ message?: string; detail?: string }>;
    const status = err.response?.status ?? 0;
    const notReady = status === 404 || status === 501 || status === 0;
    const rawDetail = err.response?.data?.message ?? err.response?.data?.detail;
    // FastAPI validation errors (422) return `detail` as an ARRAY of objects,
    // not a string. Normalize anything non-string into a safe string so it
    // is never passed as an i18next translation key (which expects a string).
    let backendMessage: string | undefined;
    if (typeof rawDetail === 'string') {
      backendMessage = rawDetail;
    } else if (Array.isArray(rawDetail)) {
      backendMessage = rawDetail.map((d: unknown) => (typeof d === 'string' ? d : (d as { msg?: string })?.msg ?? JSON.stringify(d))).join('; ');
    } else if (rawDetail != null) {
      backendMessage = JSON.stringify(rawDetail);
    }
    const message = notReady
      ? 'errors.serviceNotAvailable'
      : backendMessage || err.message || 'errors.unknown';
    return { status, message, notReady };
  }
  return { status: 0, message: 'errors.unknown', notReady: true };
}

async function request<T>(promise: Promise<{ data: T }>, opts?: { silent?: boolean }): Promise<T | null> {
  try {
    const res = await promise;
    return res.data;
  } catch (error) {
    const { message, notReady, status } = describeError(error);
    if (!opts?.silent) {
      emitToast({
        type: notReady ? 'warning' : 'error',
        message,
        detail: notReady ? `HTTP ${status || 'network'}` : undefined,
      });
    }
    return null;
  }
}

// ---------------------------------------------------------------------------
// Health
// ---------------------------------------------------------------------------
export const getHealth = () => request<{ status: string; version?: string }>(http.get('/health'));

// ---------------------------------------------------------------------------
// Projects
// ---------------------------------------------------------------------------
export const getProjects = () => request<Project[]>(http.get('/projects'));
export const getProject = (id: string) => request<Project>(http.get(`/projects/${id}`));
export const createProject = (data: Partial<Project> & { name: string }) =>
  request<Project>(http.post('/projects', data));
export const updateProject = (id: string, data: Partial<Project>) =>
  request<Project>(http.put(`/projects/${id}`, data));
export const deleteProject = (id: string) => request<void>(http.delete(`/projects/${id}`));

// ---------------------------------------------------------------------------
// References
// ---------------------------------------------------------------------------
export const getReferences = (projectId: string, params?: Record<string, unknown>) =>
  request<Paginated<Reference> | Reference[]>(http.get(`/projects/${projectId}/references`, { params }));

export const getReference = (id: string) => request<Reference>(http.get(`/references/${id}`));

export const updateReference = (id: string, data: Partial<Reference>) =>
  request<Reference>(http.put(`/references/${id}`, data));

export const deleteReference = (id: string) => request<void>(http.delete(`/references/${id}`));

export const addManualReference = (
  projectId: string,
  data: { doi?: string; title?: string; url?: string; authors?: string; year?: number },
) => request<Reference>(http.post(`/projects/${projectId}/references/manual`, data));

export const importReferenceFiles = (projectId: string, files: File[]) => {
  const form = new FormData();
  files.forEach((file) => form.append('files', file));
  return request<Reference[]>(
    http.post(`/projects/${projectId}/references/import`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
  );
};

export const importPastedReferences = (projectId: string, text: string) =>
  request<Reference[]>(http.post(`/projects/${projectId}/references/import-text`, { text }));

export const bulkReferenceAction = (
  projectId: string,
  action: 'retry' | 'download' | 'delete' | 'export' | 'merge',
  referenceIds: string[],
  extra?: Record<string, unknown>,
) => request<{ affected: number }>(http.post(`/projects/${projectId}/references/bulk`, { action, reference_ids: referenceIds, ...extra }));

export const exportReferences = (projectId: string, format: string, referenceIds?: string[]) =>
  request<Blob>(
    http.post(
      `/projects/${projectId}/references/export`,
      { format, reference_ids: referenceIds },
      { responseType: 'blob' },
    ),
  );

// ---------------------------------------------------------------------------
// Search
// ---------------------------------------------------------------------------
export const triggerSearch = (referenceId: string) =>
  request<{ job_id: string }>(http.post(`/search/references/${referenceId}/start`));

export const triggerProjectSearch = (projectId: string) =>
  request<{ job_id: string }>(http.post(`/search/projects/${projectId}/start`));

export const getSearchResults = (referenceId: string) =>
  request<SearchResult[]>(http.get(`/search/references/${referenceId}/results`));

export const confirmSearchMatch = (referenceId: string, resultId: string) =>
  request<Reference>(http.post(`/search/references/${referenceId}/confirm`, { result_id: resultId }));

export const getSearchStatus = (jobId: string) =>
  request<{ job_id: string; status: string; processed: number; total: number }>(http.get(`/search/jobs/${jobId}`));

// ---------------------------------------------------------------------------
// Downloads
// ---------------------------------------------------------------------------
export const listDownloads = (params?: Record<string, unknown>) =>
  request<Paginated<DownloadItem> | DownloadItem[]>(http.get('/downloads', { params }));

export const startDownload = (referenceId: string) =>
  request<DownloadItem>(http.post('/downloads/start', { reference_id: referenceId }));

export const pauseDownload = (id: string) => request<DownloadItem>(http.post(`/downloads/${id}/pause`));
export const resumeDownload = (id: string) => request<DownloadItem>(http.post(`/downloads/${id}/resume`));
export const cancelDownload = (id: string) => request<DownloadItem>(http.post(`/downloads/${id}/cancel`));
export const retryDownload = (id: string) => request<DownloadItem>(http.post(`/downloads/${id}/retry`));

export const pauseAllDownloads = (projectId: string) =>
  request<{ affected: number }>(http.post('/downloads/pause-all', { project_id: projectId }));
export const resumeAllDownloads = (projectId: string) =>
  request<{ affected: number }>(http.post('/downloads/resume-all', { project_id: projectId }));
export const stopAllDownloads = (projectId: string) =>
  request<{ affected: number }>(http.post('/downloads/stop-all', { project_id: projectId }));

// ---------------------------------------------------------------------------
// Reports
// ---------------------------------------------------------------------------
export const getReportSummary = (projectId: string) =>
  request<ReportSummary>(http.get(`/reports/${projectId}/summary`));

export const getReportDetails = (projectId: string, params?: Record<string, unknown>) =>
  request<Paginated<Reference> | Reference[]>(http.get(`/reports/${projectId}/details`, { params }));

export const getProviderStatistics = (projectId: string) =>
  request<{ provider_name: string; discovered: number; downloaded: number }[]>(
    http.get(`/reports/${projectId}/provider-statistics`),
  );

export async function downloadReportFile(
  projectId: string,
  format: 'xlsx' | 'csv' | 'pdf' | 'html' | 'json' | 'txt',
  categories?: string[],
): Promise<boolean> {
  const data = await request<Blob>(
    http.get(`/reports/${projectId}/export`, {
      params: { format, categories: categories?.join(',') },
      responseType: 'blob',
    }),
  );
  if (!data) return false;
  const url = window.URL.createObjectURL(data);
  const link = document.createElement('a');
  link.href = url;
  link.download = `report_${projectId}.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
  return true;
}

// ---------------------------------------------------------------------------
// Providers
// ---------------------------------------------------------------------------
export const listProviders = () => request<Provider[]>(http.get('/providers'));
export const updateProvider = (id: string, data: Partial<Provider>) =>
  request<Provider>(http.put(`/providers/${id}`, data));
export const testProviderConnection = (id: string) =>
  request<{ status: string; latency_ms?: number; message?: string }>(http.post(`/providers/${id}/test`));
export const addCustomProvider = (data: CustomProviderInput) =>
  request<Provider>(http.post('/providers/custom', data));
export const deleteProvider = (id: string) => request<void>(http.delete(`/providers/${id}`));

// ---------------------------------------------------------------------------
// Settings
// ---------------------------------------------------------------------------
export const getSettings = () => request<Settings>(http.get('/settings'));
export const updateSettings = (data: Partial<Settings>) => request<Settings>(http.put('/settings', data));

// ---------------------------------------------------------------------------
// Local Library
// ---------------------------------------------------------------------------
export const getLocalLibrary = (params?: Record<string, unknown>) =>
  request<Paginated<LocalLibraryItem> | LocalLibraryItem[]>(http.get('/local-library', { params }));
export const updateLocalLibraryItem = (id: string, data: Partial<LocalLibraryItem>) =>
  request<LocalLibraryItem>(http.put(`/local-library/${id}`, data));
export const revealLocalLibraryItem = (id: string) => request<void>(http.post(`/local-library/${id}/reveal`));

// ---------------------------------------------------------------------------
// Filesystem (server-side folder browser for the output-directory picker)
// ---------------------------------------------------------------------------
export interface FolderEntry {
  name: string;
  path: string;
}
export interface BrowseFoldersResult {
  current_path: string;
  parent_path: string | null;
  folders: FolderEntry[];
  drives: FolderEntry[];
}

export const browseFolders = (path?: string) =>
  request<BrowseFoldersResult>(http.get('/browse-folders', { params: path ? { path } : undefined }), { silent: true });

export const createFolder = (parentPath: string, name: string) =>
  request<FolderEntry>(http.post('/browse-folders/create', { parent_path: parentPath, name }));

export { emitToast };
export default http;
