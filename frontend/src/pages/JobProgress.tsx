import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { CheckCircle2, AlertTriangle, ArrowRight, Loader2, Sparkles, FileText } from 'lucide-react';
import { getJob, getRepositoryDocuments, getRepository, Job, DocumentItem, Repository } from '../api/client';
import { DocumentCard } from '../components/DocumentCard';
import { DocumentModal } from '../components/DocumentModal';

export const JobProgress: React.FC = () => {
  const { jobId } = useParams<{ jobId: string }>();
  const navigate = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [repo, setRepo] = useState<Repository | null>(null);
  const [document, setDocument] = useState<DocumentItem | null>(null);
  const [previewDoc, setPreviewDoc] = useState<DocumentItem | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!jobId) return;

    let intervalId: any = null;

    const poll = async () => {
      try {
        const data = await getJob(jobId);
        setJob(data);

        if (data.status === 'completed' || data.status === 'failed') {
          clearInterval(intervalId);

          if (data.status === 'completed' && data.repository_id) {
            // Fetch repository details
            try {
              const r = await getRepository(data.repository_id);
              setRepo(r);
            } catch (e) {
              console.error('Failed to load repo', e);
            }

            // If this was a document generation job, fetch the generated document
            if (data.job_type === 'generation') {
              try {
                const docsData = await getRepositoryDocuments(data.repository_id);
                const matchingDoc = (docsData.documents || []).find((d) => d.job_id === data.id) ||
                  docsData.documents?.[0];
                if (matchingDoc) {
                  setDocument(matchingDoc);
                }
              } catch (e) {
                console.error('Failed to fetch generated document', e);
              }
            }
          }
        }
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Failed to poll job status.');
        clearInterval(intervalId);
      }
    };

    poll();
    intervalId = setInterval(poll, 2000);

    return () => clearInterval(intervalId);
  }, [jobId]);

  if (!job) {
    return (
      <div className="flex flex-col items-center justify-center p-16 space-y-4">
        <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
        <p className="text-sm text-slate-500">Loading job status...</p>
      </div>
    );
  }

  const isCompleted = job.status === 'completed';
  const isFailed = job.status === 'failed';

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900">
          Job Execution Progress
        </h2>
        <p className="text-sm text-slate-500 mt-1">
          {job.job_type === 'analysis'
            ? 'Analyzing repository source code and indexing semantic knowledge base.'
            : 'Synthesizing complete project documentation using multi-agent pipeline.'}
        </p>
      </div>

      <div className="bg-white p-8 rounded-xl border border-slate-200 shadow-sm space-y-6">
        <div className="flex items-center justify-between pb-6 border-b border-slate-100">
          <div>
            <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
              Job ID
            </span>
            <p className="font-mono text-sm text-slate-800 mt-0.5">{job.id}</p>
          </div>
          <span
            className={`px-3 py-1 text-xs font-bold rounded-full ${
              isCompleted
                ? 'bg-emerald-100 text-emerald-800'
                : isFailed
                ? 'bg-rose-100 text-rose-800'
                : 'bg-blue-100 text-blue-800 animate-pulse'
            }`}
          >
            {job.status.toUpperCase()}
          </span>
        </div>

        {/* Status display */}
        <div className="p-5 rounded-lg bg-slate-50 border border-slate-200 flex items-center space-x-4">
          {!isCompleted && !isFailed ? (
            <Loader2 className="w-6 h-6 animate-spin text-blue-600 shrink-0" />
          ) : isCompleted ? (
            <CheckCircle2 className="w-6 h-6 text-emerald-600 shrink-0" />
          ) : (
            <AlertTriangle className="w-6 h-6 text-rose-600 shrink-0" />
          )}
          <div className="flex-1">
            <h4 className="text-sm font-semibold text-slate-900">
              {isCompleted ? 'Pipeline Completed' : isFailed ? 'Pipeline Error' : 'Current Phase'}
            </h4>
            <p className="text-sm text-slate-600 mt-0.5">
              {job.progress_message || 'Processing in background...'}
            </p>
          </div>
        </div>

        {job.error_message && (
          <div className="p-4 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-sm">
            <p className="font-semibold">Error Message:</p>
            <p className="font-mono text-xs mt-1">{job.error_message}</p>
          </div>
        )}

        {/* Navigation Action Buttons */}
        <div className="flex justify-end pt-4 border-t border-slate-100 space-x-3">
          {job.repository_id && (
            <button
              onClick={() => navigate(`/repositories/${job.repository_id}`)}
              className="inline-flex items-center px-4 py-2 rounded-lg bg-slate-900 text-white font-medium text-sm hover:bg-slate-800 transition"
            >
              {job.job_type === 'analysis' && isCompleted ? (
                <>
                  Proceed to Generate Documentation <ArrowRight className="w-4 h-4 ml-2" />
                </>
              ) : (
                <>
                  Repository Overview <ArrowRight className="w-4 h-4 ml-2" />
                </>
              )}
            </button>
          )}
          {job.job_type === 'generation' && isCompleted && (
            <button
              onClick={() => navigate('/documents')}
              className="inline-flex items-center px-4 py-2 rounded-lg bg-blue-50 text-blue-700 font-medium text-sm hover:bg-blue-100 transition"
            >
              All Documents <ArrowRight className="w-4 h-4 ml-2" />
            </button>
          )}
        </div>
      </div>

      {/* Generated Documentation Card — Visible immediately when generation finishes */}
      {isCompleted && document && (
        <div className="space-y-4 animate-in fade-in slide-in-from-bottom-2 duration-300">
          <div className="flex items-center space-x-2">
            <Sparkles className="w-5 h-5 text-blue-600" />
            <h3 className="text-lg font-bold text-slate-900">Generated Project Documentation</h3>
          </div>
          <DocumentCard
            doc={document}
            repoName={repo?.name}
            onPreview={(d) => setPreviewDoc(d)}
          />
        </div>
      )}

      {/* Preview Modal Dialog */}
      <DocumentModal
        doc={previewDoc}
        onClose={() => setPreviewDoc(null)}
      />
    </div>
  );
};
