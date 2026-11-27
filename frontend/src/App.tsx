import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { Layout } from './layouts/Layout';
import { Dashboard } from './pages/Dashboard';
import { NewAnalysis } from './pages/NewAnalysis';
import { JobProgress } from './pages/JobProgress';
import { RepositoryOverview } from './pages/RepositoryOverview';
import { DocumentsList } from './pages/DocumentsList';
import { Diagnostics } from './pages/Diagnostics';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  return (
    <Router>
      <Layout>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/analyze" element={<NewAnalysis />} />
          <Route path="/jobs/:jobId" element={<JobProgress />} />
          <Route path="/repositories" element={<Dashboard />} />
          <Route path="/repositories/:repoId" element={<RepositoryOverview />} />
          <Route path="/documents" element={<DocumentsList />} />
          <Route path="/health" element={<Diagnostics />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </Router>
  );
}

export default App;
