// Client-side preview of the backend filename template, mirroring
// PART 6.1 of the spec. The backend performs the authoritative sanitization
// at download time; this is only a live preview shown in Settings.

export interface FilenameTemplateContext {
  first_author?: string;
  year?: string | number;
  title?: string;
  short_title?: string;
  doi?: string;
  journal?: string;
  custom_name?: string;
}

const SAMPLE_CONTEXT: FilenameTemplateContext = {
  first_author: 'Smith',
  year: 2024,
  title: 'Deep_Learning_for_Remote_Sensing',
  short_title: 'Deep_Learning',
  doi: '10.1000_sample.doi',
  journal: 'Nature',
  custom_name: 'custom_name',
};

export function sanitizeFilenameSegment(value: string): string {
  return value
    .normalize('NFKC')
    .replace(/[\\/:*?"<>|]/g, '')
    .replace(/\.{2,}/g, '.')
    .replace(/\s+/g, '_')
    .slice(0, 180);
}

export function previewFilenameTemplate(template: string, context: Partial<FilenameTemplateContext> = {}): string {
  const merged = { ...SAMPLE_CONTEXT, ...context };
  let result = template || '{first_author}_{year}_{title}';
  Object.entries(merged).forEach(([key, value]) => {
    result = result.replaceAll(`{${key}}`, String(value ?? ''));
  });
  if (!result.toLowerCase().endsWith('.pdf')) result += '.pdf';
  return sanitizeFilenameSegment(result.replace('.pdf', '')) + '.pdf';
}
