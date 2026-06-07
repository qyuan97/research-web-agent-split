import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider, useMutation, useQuery } from '@tanstack/react-query';
import { Activity, CheckCircle2, Circle, Download, ExternalLink, FileDown, Play, Search, Table2 } from 'lucide-react';
import './styles.css';

type JobStatus = 'queued' | 'running' | 'done' | 'failed';

type ExtractedTable = {
  title: string;
  headers: string[];
  rows: { cells: string[]; source_url: string; source_section: string; confidence: number }[];
  source_url: string;
};

type Job = {
  id: string;
  status: JobStatus;
  url: string;
  instruction: string;
  error?: string | null;
  exports: {
    filename: string;
    label: string;
    media_type: string;
    url: string;
  }[];
  progress: {
    step: string;
    message: string;
    created_at: string;
    metadata: Record<string, unknown>;
  }[];
  result?: {
    plan: {
      entity_name: string;
      output_mode: string;
      follow_link_patterns: string[];
      max_tables_per_entity?: number | null;
      confidence: number;
      rationale: string;
    };
    documents: { url: string; title: string; markdown: string; links: { url: string; text: string }[] }[];
    entities: { name: string; url: string; tables: ExtractedTable[] }[];
    tables: ExtractedTable[];
    warnings: string[];
  } | null;
};

const queryClient = new QueryClient();
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:18810').replace(/\/$/, '');

function apiUrl(path: string) {
  return `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
}

async function createJob(input: { url: string; instruction: string }) {
  const response = await fetch(apiUrl('/api/jobs'), {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(input)
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json() as Promise<Job>;
}

async function fetchJob(id: string) {
  const response = await fetch(apiUrl(`/api/jobs/${id}`));
  if (!response.ok) throw new Error(await response.text());
  return response.json() as Promise<Job>;
}

function AgentApp() {
  const [url, setUrl] = useState('https://projects.propublica.org/trump-team-financial-disclosures/');
  const [instruction, setInstruction] = useState('按人头爬取，每个人按照网站分类的表爬取7张表');
  const [jobId, setJobId] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: createJob,
    onSuccess: (job) => setJobId(job.id)
  });

  const jobQuery = useQuery({
    queryKey: ['job', jobId],
    queryFn: () => fetchJob(jobId as string),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === 'done' || status === 'failed' ? false : 1200;
    }
  });

  const job = jobQuery.data;
  const latestProgress = job?.progress?.[job.progress.length - 1];
  const tables = useMemo(() => {
    if (!job?.result) return [];
    const entityTables = job.result.entities.flatMap((entity) =>
      entity.tables.map((table) => ({ entity: entity.name, table }))
    );
    return entityTables.length ? entityTables : job.result.tables.map((table) => ({ entity: 'Entry page', table }));
  }, [job]);
  const totalRows = useMemo(() => tables.reduce((sum, item) => sum + item.table.rows.length, 0), [tables]);
  const planSource = job?.result?.plan.rationale?.toLowerCase().includes('rule-based') ? 'Default rules' : 'DeepSeek plan';
  const taskMatch = job?.result ? Math.round(job.result.plan.confidence * 100) : 0;
  const primaryCsv = job?.exports.find((file) => file.filename.endsWith('.csv'));

  useEffect(() => {
    document.title = job ? `${job.status} - Research Web Agent` : 'Research Web Agent';
  }, [job]);

  return (
    <main className="app-shell">
      <section className="workspace">
        <div className="query-panel">
          <div className="panel-title">
            <Search size={18} />
            <span>Research Web Agent</span>
          </div>
          <label>
            URL
            <input value={url} onChange={(event) => setUrl(event.target.value)} />
          </label>
          <label>
            Extraction request
            <textarea value={instruction} onChange={(event) => setInstruction(event.target.value)} rows={5} />
          </label>
          <button
            className="primary"
            disabled={mutation.isPending}
            onClick={() => mutation.mutate({ url, instruction })}
          >
            <Play size={16} />
            Run extraction
          </button>
          {mutation.error ? <p className="error">{String(mutation.error)}</p> : null}
        </div>

        <div className="result-panel">
          <div className="result-header">
            <div>
              <p className="eyebrow">Job</p>
              <h1>{job ? job.id : 'No job yet'}</h1>
            </div>
            <div className={`status ${job?.status ?? 'queued'}`}>{job?.status ?? 'idle'}</div>
          </div>

          {job ? (
            <div className="progress-panel">
              <div className="progress-current">
                <Activity size={18} />
                <div>
                  <p className="eyebrow">Current step</p>
                  <strong>{latestProgress?.message ?? 'Waiting for job updates'}</strong>
                </div>
              </div>
              <div className="timeline">
                {(job.progress ?? []).map((event, index) => {
                  const isLast = index === job.progress.length - 1;
                  return (
                    <div className={`timeline-row ${isLast ? 'active' : ''}`} key={`${event.step}-${event.created_at}-${index}`}>
                      <div className="timeline-icon">
                        {isLast && job.status !== 'done' && job.status !== 'failed' ? <Circle size={14} /> : <CheckCircle2 size={14} />}
                      </div>
                      <div>
                        <div className="timeline-main">
                          <span>{event.message}</span>
                          <time>{new Date(event.created_at).toLocaleTimeString()}</time>
                        </div>
                        <p>{event.step}</p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ) : null}

          {job?.result ? (
            <>
              <section className="summary-grid">
                <div className="summary-card">
                  <p>Entities</p>
                  <strong>{job.result.entities.length || (tables.length ? 1 : 0)}</strong>
                </div>
                <div className="summary-card">
                  <p>Tables</p>
                  <strong>{tables.length}</strong>
                </div>
                <div className="summary-card">
                  <p>Rows</p>
                  <strong>{totalRows}</strong>
                </div>
                <a className="summary-action" href={primaryCsv ? apiUrl(primaryCsv.url) : '#'} download>
                  <FileDown size={18} />
                  Download CSV
                </a>
              </section>
              <section className="result-notes">
                <div>
                  <p className="eyebrow">Extraction scope</p>
                  <strong>{job.result.documents.length} page{job.result.documents.length === 1 ? '' : 's'} processed</strong>
                  <span>Entry page plus selected same-site detail links. The app does not download the entire website by default.</span>
                </div>
                <div>
                  <p className="eyebrow">Plan</p>
                  <strong>{planSource}</strong>
                  <span>Task match {taskMatch}%. This is a planning confidence score, not a data-accuracy guarantee.</span>
                </div>
                <div>
                  <p className="eyebrow">Result files</p>
                  <strong>{job.exports.length} file{job.exports.length === 1 ? '' : 's'} generated</strong>
                  <span>CSV files are planned from this task and the tables found on the site. Fields are not fixed templates.</span>
                </div>
              </section>
              <section className="download-grid">
                {job.exports.map((file) => (
                  <a className="download-card" href={apiUrl(file.url)} download key={file.filename}>
                    <Download size={17} />
                    <div>
                      <strong>{file.label}</strong>
                      <span>{file.filename}</span>
                    </div>
                  </a>
                ))}
              </section>
              <div className="tables">
                {tables.map(({ entity, table }, index) => (
                  <details className="table-card" key={`${entity}-${table.title}-${index}`}>
                    <summary className="table-card-header">
                      <div>
                        <p>{entity}</p>
                        <h2>{table.title}</h2>
                        <span>{table.rows.length} rows · {table.headers.length} columns</span>
                      </div>
                      <a href={table.source_url} target="_blank" rel="noreferrer" title="Open source" onClick={(event) => event.stopPropagation()}>
                        <ExternalLink size={16} />
                      </a>
                    </summary>
                    <div className="table-scroll">
                      <table>
                        <thead>
                          <tr>{table.headers.map((header) => <th key={header}>{header}</th>)}</tr>
                        </thead>
                        <tbody>
                          {table.rows.slice(0, 12).map((row, rowIndex) => (
                            <tr key={rowIndex}>{table.headers.map((_, cellIndex) => <td key={cellIndex}>{row.cells[cellIndex] ?? ''}</td>)}</tr>
                          ))}
                        </tbody>
                      </table>
                      {table.rows.length > 12 ? (
                        <div className="table-note">Showing first 12 rows. Download the matching CSV for the full result.</div>
                      ) : null}
                    </div>
                  </details>
                ))}
              </div>
            </>
          ) : (
            <div className="empty-state">
              <Table2 size={34} />
              <p>Submit a URL and extraction request to generate structured tables with source links.</p>
            </div>
          )}

          {job?.error ? <p className="error">{job.error}</p> : null}
          {job?.result?.warnings?.length ? <p className="warning">{job.result.warnings.join(' | ')}</p> : null}
        </div>
      </section>
    </main>
  );
}

createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <AgentApp />
    </QueryClientProvider>
  </React.StrictMode>
);
