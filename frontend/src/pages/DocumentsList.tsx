import React, { useEffect, useState } from 'react';
import { getDocuments, DocumentItem } from '../api/client';
import { DocumentCard } from '../components/DocumentCard';
import { DocumentModal } from '../components/DocumentModal';

export const DocumentsList: React.FC = () => {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [previewDoc, setPreviewDoc] = useState<DocumentItem | null>(null);

  const fetchDocs = async () => {
    try {
      const data = await getDocuments();
      setDocuments(data.documents || []);
    } catch (err) {
      console.error('Failed to load documents', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDocs();

    // Auto-refresh every 3 seconds if any document is pending or generating
    const interval = setInterval(() => {
      fetchDocs();
    }, 3000);

    return () => clearInterval(interval);
  }, []);

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">Generated Documents</h2>
          <p className="text-sm text-slate-500 mt-1">
            Preview document specifications directly in the application or download verified PDF, DOCX, and Markdown files.
          </p>
        </div>
        <button
          onClick={() => {
            setLoading(true);
            fetchDocs();
          }}
          className="px-4 py-2 text-xs font-semibold rounded-lg bg-blue-50 text-blue-700 hover:bg-blue-100 transition shadow-sm"
        >
          ↻ Refresh List
        </button>
      </div>

      <div className="space-y-4">
        {loading ? (
          <div className="bg-white rounded-xl border border-slate-200 p-12 text-center text-slate-400">
            Loading documents...
          </div>
        ) : documents.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 p-16 text-center text-slate-500">
            No documentation packages generated yet. Ingest a repository and generate documents to view them here.
          </div>
        ) : (
          documents.map((doc) => (
            <DocumentCard
              key={doc.id}
              doc={doc}
              onPreview={(d) => setPreviewDoc(d)}
            />
          ))
        )}
      </div>

      {/* Interactive Modal Preview Dialog */}
      <DocumentModal
        doc={previewDoc}
        onClose={() => setPreviewDoc(null)}
      />
    </div>
  );
};
