import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, FileText, CheckCircle2, Clock, ArrowRight } from 'lucide-react';
import { getRepositories, getDocuments, Repository, DocumentItem } from '../api/client';

export const Dashboard: React.FC = () => {
  const [repos, setRepos] = useState<Repository[]>([]);
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [reposRes, docsRes] = await Promise.all([
          getRepositories(),
          getDocuments(),
        ]);
        setRepos(reposRes.repositories || []);
        setDocs(docsRes.documents || []);
      } catch (err) {
        console.error('Failed to load dashboard metrics:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900">System Dashboard</h2>
        <p className="text-sm text-slate-500 mt-1">
          High-level overview of ingested repositories, knowledge bases, and generated specifications.
        </p>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-slate-500">Total Repositories</span>
            <BookOpen className="w-5 h-5 text-blue-600" />
          </div>
          <p className="text-3xl font-bold text-slate-900 mt-3">{repos.length}</p>
        </div>

        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-slate-500">Active Knowledge Bases</span>
            <CheckCircle2 className="w-5 h-5 text-emerald-600" />
          </div>
          <p className="text-3xl font-bold text-slate-900 mt-3">
            {repos.filter((r) => r.status === 'ready').length}
          </p>
        </div>

        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-slate-500">Documents Created</span>
            <FileText className="w-5 h-5 text-indigo-600" />
          </div>
          <p className="text-3xl font-bold text-slate-900 mt-3">{docs.length}</p>
        </div>

        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-slate-500">Vector Chunks Indexed</span>
            <Clock className="w-5 h-5 text-amber-600" />
          </div>
          <p className="text-3xl font-bold text-slate-900 mt-3">
            {repos.reduce((acc, r) => acc + (r.file_count || 0), 0)} files
          </p>
        </div>
      </div>

      {/* Recent Repositories */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-6 border-b border-slate-200 flex items-center justify-between">
          <h3 className="font-semibold text-slate-900">Recent Repositories</h3>
          <Link to="/analyze" className="text-sm text-blue-600 hover:text-blue-700 font-medium inline-flex items-center">
            Analyze New Repo <ArrowRight className="w-4 h-4 ml-1" />
          </Link>
        </div>
        <div className="divide-y divide-slate-100">
          {loading ? (
            <div className="p-8 text-center text-slate-400">Loading repositories...</div>
          ) : repos.length === 0 ? (
            <div className="p-8 text-center text-slate-500">
              No repositories analyzed yet.{' '}
              <Link to="/analyze" className="text-blue-600 underline">
                Analyze your first repository
              </Link>
            </div>
          ) : (
            repos.slice(0, 5).map((repo) => (
              <div key={repo.id} className="p-5 flex items-center justify-between hover:bg-slate-50 transition">
                <div>
                  <h4 className="font-semibold text-slate-900">{repo.name}</h4>
                  <p className="text-xs text-slate-500">{repo.url}</p>
                  <div className="flex gap-2 mt-2">
                    {repo.primary_language && (
                      <span className="px-2 py-0.5 rounded text-xs bg-slate-100 text-slate-700 font-medium">
                        {repo.primary_language}
                      </span>
                    )}
                    {(repo.frameworks || []).slice(0, 3).map((fw) => (
                      <span key={fw} className="px-2 py-0.5 rounded text-xs bg-blue-50 text-blue-700 font-medium">
                        {fw}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="flex items-center space-x-4">
                  <span
                    className={`px-2.5 py-1 text-xs font-semibold rounded-full ${
                      repo.status === 'ready'
                        ? 'bg-emerald-100 text-emerald-800'
                        : repo.status === 'failed'
                        ? 'bg-rose-100 text-rose-800'
                        : 'bg-amber-100 text-amber-800'
                    }`}
                  >
                    {repo.status.toUpperCase()}
                  </span>
                  <Link
                    to={`/repositories/${repo.id}`}
                    className="px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-100 text-slate-700 hover:bg-slate-200"
                  >
                    View Details
                  </Link>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
