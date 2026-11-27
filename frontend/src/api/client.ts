import axios from 'axios';

const api = axios.create({
  baseURL: 'http://127.0.0.1:8000/api',
  timeout: 30000,
});

export interface Repository {
  id: string;
  url: string;
  name: string;
  owner?: string;
  description?: string;
  primary_language?: string;
  languages?: Record<string, number>;
  frameworks?: string[];
  dependency_manifests?: string[];
  entry_points?: string[];
  file_count: number;
  total_size_bytes: number;
  status: string;
  error_message?: string;
  created_at: string;
  updated_at: string;
}

export interface Job {
  id: string;
  repository_id?: string;
  job_type: string;
  status: string;
  progress_message?: string;
  error_message?: string;
  result_data?: any;
  created_at: string;
  updated_at: string;
  completed_at?: string;
}

export interface DocumentItem {
  id: string;
  repository_id: string;
  job_id?: string;
  document_type: string;
  title: string;
  documentation_mode?: string;
  custom_prompt?: string;
  pdf_path?: string;
  docx_path?: string;
  markdown_path?: string;
  status: string;
  error_message?: string;
  page_count?: number;
  word_count?: number;
  created_at: string;
  updated_at: string;
  download_urls?: {
    pdf?: string;
    docx?: string;
    markdown?: string;
  };
  content?: string;
}

export const getHealth = async () => (await api.get('/health')).data;

export const analyzeRepository = async (url: string): Promise<Job> => {
  const res = await api.post('/repositories/analyze', { url });
  return res.data;
};

export const getJob = async (jobId: string): Promise<Job> => {
  const res = await api.get(`/jobs/${jobId}`);
  return res.data;
};

export const getRepositories = async (): Promise<{ repositories: Repository[]; total: number }> => {
  const res = await api.get('/repositories');
  return res.data;
};

export const getRepository = async (repoId: string): Promise<Repository> => {
  const res = await api.get(`/repositories/${repoId}`);
  return res.data;
};

export const generateDocumentation = async (
  repoId: string,
  mode: 'general' | 'custom' = 'general',
  customPrompt?: string,
  outputFormats: string[] = ['pdf', 'docx', 'markdown']
): Promise<Job> => {
  const res = await api.post(`/repositories/${repoId}/documents`, {
    documentation_mode: mode,
    custom_prompt: customPrompt,
    output_formats: outputFormats,
  });
  return res.data;
};

export const generateDocuments = async (
  repoId: string,
  documentTypes: string[],
  outputFormats: string[] = ['pdf', 'docx', 'markdown']
): Promise<Job> => {
  const res = await api.post(`/repositories/${repoId}/documents`, {
    document_types: documentTypes,
    output_formats: outputFormats,
  });
  return res.data;
};

export const getDocuments = async (): Promise<{ documents: DocumentItem[]; total: number }> => {
  const res = await api.get('/documents');
  return res.data;
};

export const getRepositoryDocuments = async (repoId: string): Promise<{ documents: DocumentItem[]; total: number }> => {
  const res = await api.get(`/repositories/${repoId}/documents`);
  return res.data;
};

export const getDocument = async (docId: string): Promise<DocumentItem> => {
  const res = await api.get(`/documents/${docId}`);
  return res.data;
};

export default api;
