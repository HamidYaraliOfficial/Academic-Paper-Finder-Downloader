import { useCallback, useRef, useState } from 'react';
import { UploadCloud, FileText, X } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { formatBytes } from '@/utils/format';

interface FileDropzoneProps {
  accept?: string;
  multiple?: boolean;
  files: File[];
  onFilesChange: (files: File[]) => void;
  hint?: string;
}

export default function FileDropzone({ accept, multiple = true, files, onFilesChange, hint }: FileDropzoneProps) {
  const { t } = useTranslation();
  const [isDragging, setIsDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const addFiles = useCallback(
    (incoming: FileList | null) => {
      if (!incoming) return;
      const next = multiple ? [...files, ...Array.from(incoming)] : [Array.from(incoming)[0]];
      onFilesChange(next.filter(Boolean) as File[]);
    },
    [files, multiple, onFilesChange],
  );

  const removeFile = (index: number) => {
    onFilesChange(files.filter((_, i) => i !== index));
  };

  return (
    <div>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          addFiles(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl2 border-2 border-dashed px-6 py-10 text-center transition-colors ${
          isDragging
            ? 'border-accent-500 bg-accent-50/60 dark:bg-accent-900/20'
            : 'border-navy-200 bg-navy-50/40 hover:border-accent-300 dark:border-navy-700 dark:bg-navy-900/40'
        }`}
        role="button"
        tabIndex={0}
      >
        <UploadCloud className="h-9 w-9 text-accent-500" />
        <p className="text-sm font-semibold text-navy-700 dark:text-navy-200">{t('import.dropzoneTitle')}</p>
        <p className="text-xs text-navy-400 dark:text-navy-400">{hint ?? t('import.dropzoneHint')}</p>
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          multiple={multiple}
          className="hidden"
          onChange={(e) => addFiles(e.target.files)}
        />
      </div>

      {files.length > 0 && (
        <ul className="mt-3 flex flex-col gap-2">
          {files.map((file, index) => (
            <li
              key={`${file.name}-${index}`}
              className="flex items-center justify-between gap-2 rounded-lg border border-navy-100 bg-white px-3 py-2 text-xs dark:border-navy-800 dark:bg-navy-900"
            >
              <span className="flex items-center gap-2 truncate">
                <FileText className="h-4 w-4 shrink-0 text-navy-400" />
                <span className="truncate">{file.name}</span>
              </span>
              <span className="flex items-center gap-2 shrink-0">
                <span className="ltr-token text-navy-400">{formatBytes(file.size)}</span>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    removeFile(index);
                  }}
                  className="rounded-full p-1 text-navy-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-900/30"
                  aria-label={t('common.remove')}
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
