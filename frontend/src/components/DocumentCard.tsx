import React from 'react';
import { FileText, Download, Eye, CheckCircle2, Clock, AlertTriangle } from 'lucide-react';
import { DocumentItem } from '../api/client';

interface DocumentCardProps {
  doc: DocumentItem;
  repoName?: string;
  onPreview: (doc: DocumentItem) => void;
}

export const DocumentCard: React.FC<DocumentCardProps> = ({ doc, repoName, onPreview }) => {
  const isCompleted = doc.status === 'completed';
  const isFailed = doc.status === 'failed';

  return (
    <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-5 hover:border-blue-200 transition">
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2.5">
          <FileText className="w-5 h-5 text-blue-600" />
          <h4 className="font-bold text-slate-900 text-base">{doc.title}</h4>
          
          <span
            className={`px-2.5 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${
              isCompleted
                ? 'bg-emerald-100 text-emerald-800'
                : isFailed
                ? 'bg-rose-100 text-rose-800'
                : 'bg-amber-100 text-amber-800 animate-pulse'
            }`}
          >
            {doc.status}
          </span>

          <span className="px-2.5 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-blue-100 text-blue-800">
            Mode: {doc.documentation_mode || 'General'}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
          {repoName && (
            <span>Repository: <strong className="text-slate-700">{repoName}</strong></span>
          )}
          <span>Word Count: <strong className="text-slate-700">{doc.word_count || 'N/A'}</strong></span>
          <span>Created: <strong className="text-slate-700">{new Date(doc.created_at).toLocaleString()}</strong></span>
        </div>

        {doc.custom_prompt && (
          <p className="text-xs text-slate-600 italic bg-slate-50 px-3 py-1.5 rounded-lg border border-slate-100 max-w-2xl">
            Focus: "{doc.custom_prompt}"
          </p>
        )}

        {doc.error_message && (
          <p className="text-xs text-amber-800 bg-amber-50 p-2.5 rounded-lg border border-amber-200">
            {doc.error_message}
          </p>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2 shrink-0">
        {isCompleted ? (
          <>
            <button
              onClick={() => onPreview(doc)}
              className="px-3.5 py-2 rounded-lg border border-blue-600 bg-blue-50 text-blue-700 hover:bg-blue-100 text-xs font-semibold inline-flex items-center transition shadow-sm"
            >
              <Eye className="w-3.5 h-3.5 mr-1.5" /> View Preview
            </button>

            {doc.download_urls?.pdf && (
              <a
                href={`http://127.0.0.1:8000${doc.download_urls.pdf}`}
                target="_blank"
                rel="noreferrer"
                className="px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-100 inline-flex items-center transition"
              >
                <Download className="w-3.5 h-3.5 mr-1 text-rose-600" /> PDF
              </a>
            )}

            {doc.download_urls?.docx && (
              <a
                href={`http://127.0.0.1:8000${doc.download_urls.docx}`}
                target="_blank"
                rel="noreferrer"
                className="px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-100 inline-flex items-center transition"
              >
                <Download className="w-3.5 h-3.5 mr-1 text-blue-600" /> DOCX
              </a>
            )}

            {doc.download_urls?.markdown && (
              <a
                href={`http://127.0.0.1:8000${doc.download_urls.markdown}`}
                target="_blank"
                rel="noreferrer"
                className="px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-100 inline-flex items-center transition"
              >
                <Download className="w-3.5 h-3.5 mr-1 text-slate-600" /> Markdown
              </a>
            )}
          </>
        ) : (
          <span className="text-xs text-slate-400 italic">Processing document...</span>
        )}
      </div>
    </div>
  );
};
