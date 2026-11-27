import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { GitBranch, AlertCircle, ArrowRight } from 'lucide-react';
import { analyzeRepository } from '../api/client';

export const NewAnalysis: React.FC = () => {
  const [url, setUrl] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const trimmed = url.trim();
    if (!trimmed.startsWith('https://github.com/')) {
      setError('Please provide a valid public HTTPS GitHub repository URL (e.g. https://github.com/owner/repo)');
      return;
    }

    setLoading(true);
    try {
      const job = await analyzeRepository(trimmed);
      navigate(`/jobs/${job.id}`);
    } catch (err: any) {
      setError(
        err.response?.data?.detail || err.response?.data?.error || 'Failed to start repository analysis.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-8">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900">Analyze New Repository</h2>
        <p className="text-sm text-slate-500 mt-1">
          Provide a public GitHub repository. DocAI will safely clone, parse code structures with Tree-sitter,
          and build a local FAISS vector knowledge base.
        </p>
      </div>

      <div className="bg-white p-8 rounded-xl border border-slate-200 shadow-sm space-y-6">
        <form onSubmit={handleSubmit} className="space-y-6">
          <div>
            <label className="block text-sm font-semibold text-slate-700 mb-2">
              GitHub Repository HTTPS URL
            </label>
            <div className="relative">
              <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none">
                <GitBranch className="h-4 w-4 text-slate-400" />
              </div>
              <input
                type="text"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://github.com/fastapi/fastapi"
                disabled={loading}
                className="w-full pl-10 pr-4 py-2.5 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent text-sm disabled:bg-slate-50"
              />
            </div>
            <p className="text-xs text-slate-400 mt-2">
              Example: <code className="text-slate-600">https://github.com/tiangolo/fastapi</code> or{' '}
              <code className="text-slate-600">https://github.com/pallets/flask</code>
            </p>
          </div>

          {error && (
            <div className="p-4 rounded-lg bg-rose-50 border border-rose-200 flex items-start space-x-3 text-rose-800 text-sm">
              <AlertCircle className="w-5 h-5 shrink-0 text-rose-500" />
              <span>{error}</span>
            </div>
          )}

          <div className="flex items-center justify-between pt-4 border-t border-slate-100">
            <span className="text-xs text-slate-400">
              Limits: Max 500MB • 10,000 files • Shallow clone (depth=1)
            </span>
            <button
              type="submit"
              disabled={loading || !url.trim()}
              className="inline-flex items-center px-5 py-2.5 rounded-lg bg-blue-600 text-white font-medium text-sm hover:bg-blue-700 transition disabled:opacity-50 shadow-sm"
            >
              {loading ? 'Initializing Ingestion...' : 'Start Ingestion & Analysis'}
              <ArrowRight className="w-4 h-4 ml-2" />
            </button>
          </div>
        </form>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-sm">
        <div className="bg-white p-5 rounded-xl border border-slate-200">
          <h4 className="font-semibold text-slate-900 mb-1">1. Ingestion</h4>
          <p className="text-slate-500 text-xs">
            HTTPS Git shallow clone into isolated temporary workspace. Strict symlink and file size filters.
          </p>
        </div>
        <div className="bg-white p-5 rounded-xl border border-slate-200">
          <h4 className="font-semibold text-slate-900 mb-1">2. Tree-sitter Parsing</h4>
          <p className="text-slate-500 text-xs">
            Extracts AST symbols (classes, methods, endpoints) and boundary-aware syntax chunks.
          </p>
        </div>
        <div className="bg-white p-5 rounded-xl border border-slate-200">
          <h4 className="font-semibold text-slate-900 mb-1">3. FAISS Vector KB</h4>
          <p className="text-slate-500 text-xs">
            Sentence-transformers embeddings indexed into local persistent FAISS with JSON metadata.
          </p>
        </div>
      </div>
    </div>
  );
};
