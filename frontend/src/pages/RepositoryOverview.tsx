import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { 
  FileText, 
  ExternalLink, 
  Code, 
  Boxes, 
  FolderTree, 
  ArrowRight,
  Loader2,
  Sparkles,
  SlidersHorizontal,
  FileCheck,
  AlertTriangle
} from 'lucide-react';
import { getRepository, getRepositoryDocuments, generateDocumentation, Repository, DocumentItem } from '../api/client';
import { DocumentCard } from '../components/DocumentCard';
import { DocumentModal } from '../components/DocumentModal';

export const RepositoryOverview: React.FC = () => {
  const { repoId } = useParams<{ repoId: string }>();
  const navigate = useNavigate();
  const [repo, setRepo] = useState<Repository | null>(null);
  const [repoDocs, setRepoDocs] = useState<DocumentItem[]>([]);
  const [previewDoc, setPreviewDoc] = useState<DocumentItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [mode, setMode] = useState<'general' | 'custom'>('general');
  const [customPrompt, setCustomPrompt] = useState<string>('');
  const [generating, setGenerating] = useState(false);
  const [generateError, setGenerateError] = useState<string | null>(null);

  useEffect(() => {
    if (!repoId) return;
    const fetchRepoData = async () => {
      try {
        const [repoData, docsData] = await Promise.all([
          getRepository(repoId),
          getRepositoryDocuments(repoId).catch(() => ({ documents: [], total: 0 })),
        ]);
        setRepo(repoData);
        setRepoDocs(docsData.documents || []);
      } catch (err: any) {
        console.error('Failed to fetch repo', err);
      } finally {
        setLoading(false);
      }
    };
    fetchRepoData();
  }, [repoId]);

  const handleGenerate = async () => {
    if (!repoId) return;
    setGenerating(true);
    setGenerateError(null);
    try {
      const job = await generateDocumentation(
        repoId,
        mode,
        mode === 'custom' ? customPrompt.trim() : undefined
      );
      navigate(`/jobs/${job.id}`);
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || 'Failed to start document generation.';
      console.error('Failed to start document generation', err);
      setGenerateError(msg);
      setGenerating(false);
    }
  };

  if (loading || !repo) {
    return (
      <div className="flex flex-col items-center justify-center p-16 space-y-4">
        <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
        <p className="text-sm text-slate-500">Loading repository details...</p>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Top Header */}
      <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-3">
            <h2 className="text-2xl font-bold text-slate-900">{repo.name}</h2>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
              {repo.status.toUpperCase()}
            </span>
          </div>
          <a
            href={repo.url}
            target="_blank"
            rel="noreferrer"
            className="text-xs text-blue-600 hover:underline inline-flex items-center mt-1"
          >
            {repo.url} <ExternalLink className="w-3 h-3 ml-1" />
          </a>
        </div>
        <div className="flex items-center gap-4 text-xs text-slate-500">
          <div>
            <span className="block font-semibold text-slate-700">Source Files</span>
            <span>{repo.file_count} files discovered</span>
          </div>
          <div className="border-l border-slate-200 pl-4">
            <span className="block font-semibold text-slate-700">Primary Language</span>
            <span>{repo.primary_language || 'N/A'}</span>
          </div>
        </div>
      </div>

      {/* Code Insights Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-3">
          <div className="flex items-center space-x-2 text-slate-900 font-semibold text-sm">
            <Code className="w-4 h-4 text-blue-600" />
            <span>Languages Detected</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(repo.languages || {}).map(([lang, count]) => (
              <span key={lang} className="px-2 py-1 rounded text-xs bg-slate-100 text-slate-700">
                {lang} ({count})
              </span>
            ))}
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-3">
          <div className="flex items-center space-x-2 text-slate-900 font-semibold text-sm">
            <Boxes className="w-4 h-4 text-indigo-600" />
            <span>Frameworks & Libraries</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {(repo.frameworks || []).length > 0 ? (
              repo.frameworks?.map((fw) => (
                <span key={fw} className="px-2 py-1 rounded text-xs bg-blue-50 text-blue-700 font-medium">
                  {fw}
                </span>
              ))
            ) : (
              <span className="text-xs text-slate-400">None detected</span>
            )}
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-3">
          <div className="flex items-center space-x-2 text-slate-900 font-semibold text-sm">
            <FolderTree className="w-4 h-4 text-emerald-600" />
            <span>Manifests & Entry Points</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {(repo.dependency_manifests || []).map((m) => (
              <span key={m} className="px-2 py-1 rounded text-xs bg-emerald-50 text-emerald-700">
                {m}
              </span>
            ))}
            {(repo.entry_points || []).map((ep) => (
              <span key={ep} className="px-2 py-1 rounded text-xs bg-slate-100 font-mono text-slate-700">
                {ep}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Unified Documentation Generator Section */}
      <div className="bg-white p-8 rounded-xl border border-slate-200 shadow-sm space-y-6">
        <div>
          <div className="flex items-center space-x-2">
            <Sparkles className="w-5 h-5 text-blue-600" />
            <h3 className="text-lg font-bold text-slate-900">Project Documentation Generator</h3>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Synthesize ONE comprehensive, evidence-grounded technical documentation document for this repository.
          </p>
        </div>

        {/* Error Alert if any */}
        {generateError && (
          <div className="p-4 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
              <span>{generateError}</span>
            </div>
            <button
              onClick={() => setGenerateError(null)}
              className="text-xs font-semibold text-rose-700 hover:underline"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Mode Selector */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div
            onClick={() => setMode('general')}
            className={`p-5 rounded-xl border cursor-pointer transition flex flex-col justify-between space-y-2 ${
              mode === 'general'
                ? 'border-blue-600 bg-blue-50/50 ring-2 ring-blue-500/20'
                : 'border-slate-200 hover:border-slate-300 bg-white'
            }`}
          >
            <div className="flex items-start justify-between">
              <div className="flex items-center space-x-2.5">
                <FileCheck className="w-5 h-5 text-blue-600" />
                <h4 className="text-sm font-semibold text-slate-900">General Documentation</h4>
              </div>
              <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded bg-blue-100 text-blue-700">
                Default
              </span>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">
              Automatically analyzes the codebase and generates a complete, standardized technical document covering architecture, API, setup, design, data flow, and limitations based strictly on verified code evidence.
            </p>
          </div>

          <div
            onClick={() => setMode('custom')}
            className={`p-5 rounded-xl border cursor-pointer transition flex flex-col justify-between space-y-2 ${
              mode === 'custom'
                ? 'border-blue-600 bg-blue-50/50 ring-2 ring-blue-500/20'
                : 'border-slate-200 hover:border-slate-300 bg-white'
            }`}
          >
            <div className="flex items-start justify-between">
              <div className="flex items-center space-x-2.5">
                <SlidersHorizontal className="w-5 h-5 text-indigo-600" />
                <h4 className="text-sm font-semibold text-slate-900">Custom-Prompt Documentation</h4>
              </div>
              <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded bg-indigo-100 text-indigo-700">
                User-Directed
              </span>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">
              Direct the generator to emphasize specific subsystems, target specific audiences (e.g., onboarding, API consumers), or answer specific technical questions about the codebase.
            </p>
          </div>
        </div>

        {/* Custom Prompt Input (Active in Custom Mode) */}
        {mode === 'custom' && (
          <div className="space-y-2 animate-in fade-in slide-in-from-top-2 duration-200">
            <label className="block text-xs font-semibold text-slate-700">
              Custom Documentation Instructions
            </label>
            <textarea
              rows={4}
              value={customPrompt}
              onChange={(e) => setCustomPrompt(e.target.value)}
              placeholder="e.g., Focus primarily on the backend authentication flow and database schema. Explain how tokens are validated and provide an onboarding guide for new API developers."
              className="w-full p-3 rounded-lg border border-slate-300 text-xs focus:ring-2 focus:ring-blue-500 focus:outline-none"
            />
            <p className="text-[11px] text-slate-400">
              Your prompt directly steers semantic retrieval from the FAISS vector index and structures the unified document.
            </p>
          </div>
        )}

        {/* Action Bar */}
        <div className="flex items-center justify-between pt-4 border-t border-slate-100">
          <span className="text-xs text-slate-500">
            Exported simultaneously in: <strong>PDF</strong>, <strong>DOCX</strong>, and <strong>Markdown</strong>
          </span>
          <button
            onClick={handleGenerate}
            disabled={generating || (mode === 'custom' && !customPrompt.trim())}
            className="inline-flex items-center px-6 py-2.5 rounded-lg bg-blue-600 text-white font-medium text-sm hover:bg-blue-700 transition disabled:opacity-50 shadow-sm"
          >
            {generating ? (
              <>
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                Initializing Pipeline...
              </>
            ) : (
              <>
                Generate Complete Documentation
                <ArrowRight className="w-4 h-4 ml-2" />
              </>
            )}
          </button>
        </div>
      </div>

      {/* Previously Generated Documentation for This Repository */}
      {repoDocs.length > 0 && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-bold text-slate-900">Repository Documentation ({repoDocs.length})</h3>
            <span className="text-xs text-slate-500">Generated for this codebase</span>
          </div>
          <div className="space-y-4">
            {repoDocs.map((doc) => (
              <DocumentCard
                key={doc.id}
                doc={doc}
                repoName={repo.name}
                onPreview={(d) => setPreviewDoc(d)}
              />
            ))}
          </div>
        </div>
      )}

      {/* Interactive Modal Preview Dialog */}
      <DocumentModal
        doc={previewDoc}
        onClose={() => setPreviewDoc(null)}
      />
    </div>
  );
};
