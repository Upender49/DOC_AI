import React, { useState } from 'react';
import { FileText, Download, X, Copy, Check } from 'lucide-react';
import { DocumentItem } from '../api/client';

interface DocumentModalProps {
  doc: DocumentItem | null;
  onClose: () => void;
}

export const DocumentModal: React.FC<DocumentModalProps> = ({ doc, onClose }) => {
  const [copied, setCopied] = useState(false);

  if (!doc) return null;

  const handleCopy = () => {
    if (doc.content) {
      navigator.clipboard.writeText(doc.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4 sm:p-6 overflow-hidden">
      <div className="bg-white w-full max-w-4xl max-h-[90vh] rounded-2xl shadow-2xl flex flex-col border border-slate-200 overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Modal Header */}
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between bg-slate-50">
          <div className="flex items-center space-x-3">
            <div className="p-2 bg-blue-100 rounded-lg text-blue-700">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-bold text-slate-900 text-lg">{doc.title}</h3>
              <p className="text-xs text-slate-500">
                Mode: <span className="capitalize font-semibold text-blue-600">{doc.documentation_mode || 'General'}</span> • Words: {doc.word_count || 'N/A'} • Created: {new Date(doc.created_at).toLocaleString()}
              </p>
            </div>
          </div>

          <div className="flex items-center space-x-2">
            <button
              onClick={handleCopy}
              className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 flex items-center transition"
            >
              {copied ? <Check className="w-3.5 h-3.5 mr-1 text-emerald-600" /> : <Copy className="w-3.5 h-3.5 mr-1" />}
              {copied ? 'Copied' : 'Copy Text'}
            </button>
            <button
              onClick={onClose}
              className="p-1.5 rounded-lg hover:bg-slate-200 text-slate-500 hover:text-slate-800 transition"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Modal Body / Viewer */}
        <div className="flex-1 overflow-y-auto p-6 sm:p-8 bg-white font-sans text-slate-800 leading-relaxed text-sm">
          {doc.content ? (
            <div className="prose prose-slate max-w-none whitespace-pre-wrap font-mono text-xs bg-slate-50 p-6 rounded-xl border border-slate-200 shadow-inner">
              {doc.content}
            </div>
          ) : (
            <div className="text-center py-16 text-slate-400">
              Preview content is unavailable for this document.
            </div>
          )}
        </div>

        {/* Modal Footer / Direct Downloads */}
        <div className="px-6 py-4 border-t border-slate-200 bg-slate-50 flex items-center justify-between">
          <span className="text-xs text-slate-500">
            Download verified documentation in your preferred format:
          </span>
          <div className="flex items-center space-x-2">
            {doc.download_urls?.pdf && (
              <a
                href={`http://127.0.0.1:8000${doc.download_urls.pdf}`}
                target="_blank"
                rel="noreferrer"
                className="px-3.5 py-2 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-medium text-xs flex items-center shadow-sm transition"
              >
                <Download className="w-3.5 h-3.5 mr-1.5" /> Download PDF
              </a>
            )}
            {doc.download_urls?.docx && (
              <a
                href={`http://127.0.0.1:8000${doc.download_urls.docx}`}
                target="_blank"
                rel="noreferrer"
                className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs flex items-center shadow-sm transition"
              >
                <Download className="w-3.5 h-3.5 mr-1.5" /> Download DOCX
              </a>
            )}
            {doc.download_urls?.markdown && (
              <a
                href={`http://127.0.0.1:8000${doc.download_urls.markdown}`}
                target="_blank"
                rel="noreferrer"
                className="px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-900 text-white font-medium text-xs flex items-center shadow-sm transition"
              >
                <Download className="w-3.5 h-3.5 mr-1.5" /> Download Markdown
              </a>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
