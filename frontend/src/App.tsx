
import { useMemo, useState } from 'react';
import type { ReactNode } from 'react';

import {
  UploadCloud,
  FolderGit2,
  ShieldAlert,
  FileCode2,
  Network,
  Download,
  Search,
  AlertTriangle,
  CheckCircle2,
} from 'lucide-react';

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts';

type Finding = {
  file: string;
  severity: string;
  rule: string;
  message: string;
  line: number;
};

type FileRow = {
  path: string;
  loc: number;
  function_count: number;
  class_count: number;
  complexity: number;
  dependency_count: number;
  risk_score: number;
  risk_level: string;
};

type Summary = {
  repository_id: string;
  repository_name: string;
  total_files: number;
  analyzed_files: number;
  high_risk: number;
  medium_risk: number;
  low_risk: number;
  average_risk: number;
  languages: Record<string, number>;
  dependency_edges: number;
  files: FileRow[];
  findings: Finding[];
};

// Uses the deployed Render backend in production
// Falls back to localhost during local development
const API =
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

function Pill({ level }: { level: string }) {
  return (
    <span className={'pill ' + level.toLowerCase()}>
      {level}
    </span>
  );
}

function Metric({
  icon,
  label,
  value,
}: {
  icon: ReactNode;
  label: string;
  value: number;
}) {
  return (
    <div className="metric">
      <div className="metric-icon">{icon}</div>
      <div>
        <small>{label}</small>
        <strong>{value}</strong>
      </div>
    </div>
  );
}

export default function App() {
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [summary, setSummary] = useState<Summary | null>(null);
  const [search, setSearch] = useState('');

  async function upload() {
    if (!file) {
      setError('Select a ZIP file first.');
      return;
    }

    setBusy(true);
    setError('');
    setSummary(null);

    try {
      const body = new FormData();
      body.append('file', file);

      const response = await fetch(
        `${API}/api/repositories/upload`,
        {
          method: 'POST',
          body,
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || 'Upload failed');
      }

      const detail = await fetch(
        `${API}/api/repositories/${data.repository_id}`
      );

      const analysisData = await detail.json();

      if (!detail.ok) {
        throw new Error(
          analysisData.detail || 'Could not retrieve analysis'
        );
      }

      setSummary(analysisData);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : 'Unexpected error'
      );
    } finally {
      setBusy(false);
    }
  }

  async function downloadReport() {
    if (!summary) return;

    try {
      const response = await fetch(
        `${API}/api/repositories/${summary.repository_id}/report`
      );

      if (!response.ok) {
        throw new Error('Report download failed');
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);

      const link = document.createElement('a');
      link.href = url;
      link.download = `${summary.repository_name}-repomind-report.json`;

      document.body.appendChild(link);
      link.click();
      link.remove();

      URL.revokeObjectURL(url);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : 'Report download failed'
      );
    }
  }

  const filtered = useMemo(
    () =>
      summary?.files.filter((fileItem) =>
        fileItem.path.toLowerCase().includes(search.toLowerCase())
      ) || [],
    [summary, search]
  );

  const risks = summary
    ? [
        { name: 'High', value: summary.high_risk },
        { name: 'Medium', value: summary.medium_risk },
        { name: 'Low', value: summary.low_risk },
      ]
    : [];

  const langs = summary
    ? Object.entries(summary.languages).map(([name, count]) => ({
        name,
        count,
      }))
    : [];

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <FolderGit2 />
          <div>
            <b>RepoMind</b>
            <small>Repository intelligence</small>
          </div>
        </div>

        <p className="side-label">WORKSPACE</p>

        <div className="nav active">
          <FolderGit2 />
          Repository analysis
        </div>

        <div className="side-tip">
          <ShieldAlert />
          <span>
            Static analysis prototype
            <br />
            <small>Risk scores are estimates</small>
          </span>
        </div>

        <small className="side-foot">
          MSc Research Project · v1.0
        </small>
      </aside>

      <main>
        <header>
          <div>
            <span className="eyebrow">CODE INTELLIGENCE</span>
            <h1>Repository Overview</h1>
            <p>
              Understand code structure and identify areas that may need
              attention.
            </p>
          </div>

          <span className="status">
            <i />
            Repository API
          </span>
        </header>

        <section className="upload">
          <div className="upload-icon">
            <UploadCloud />
          </div>

          <div className="upload-body">
            <h2>Analyze a repository</h2>

            <p>
              Upload a ZIP archive. Detailed AST analysis is currently
              available for Python files.
            </p>

            <div className="controls">
              <label className="choose">
                <input
                  type="file"
                  accept=".zip"
                  onChange={(e) =>
                    setFile(e.target.files?.[0] || null)
                  }
                />

                {file ? file.name : 'Choose repository ZIP'}
              </label>

              <button
                onClick={upload}
                disabled={busy || !file}
              >
                {busy ? 'Analyzing…' : 'Upload & Analyze'}
              </button>
            </div>

            {error && (
              <div className="error">
                <AlertTriangle size={15} />
                {error}
              </div>
            )}
          </div>
        </section>

        {summary ? (
          <>
            <div className="section-title">
              <div>
                <h2>{summary.repository_name}</h2>
                <p>
                  Repository analysis ·{' '}
                  {summary.repository_id.slice(0, 8)}
                </p>
              </div>

              <button
                className="secondary"
                onClick={downloadReport}
              >
                <Download size={15} />
                Download JSON report
              </button>
            </div>

            <section className="metrics">
              <Metric
                icon={<FileCode2 />}
                label="Total files"
                value={summary.total_files}
              />

              <Metric
                icon={<FolderGit2 />}
                label="Python analyzed"
                value={summary.analyzed_files}
              />

              <Metric
                icon={<ShieldAlert />}
                label="High risk files"
                value={summary.high_risk}
              />

              <Metric
                icon={<Network />}
                label="Dependency edges"
                value={summary.dependency_edges}
              />
            </section>

            <section className="charts">
              <div className="panel">
                <h3>Risk distribution</h3>
                <p>Python files by estimated risk band</p>

                <div className="chart">
                  <ResponsiveContainer>
                    <PieChart>
                      <Pie
                        data={risks}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={55}
                        outerRadius={82}
                        paddingAngle={4}
                      >
                        {risks.map((item, index) => (
                          <Cell
                            key={item.name}
                            fill={
                              ['#d95b63', '#e3a13d', '#299b78'][index]
                            }
                          />
                        ))}
                      </Pie>

                      <Tooltip />
                      <Legend />
                    </PieChart>
                  </ResponsiveContainer>
                </div>

                <small className="average">
                  Average risk score: {summary.average_risk}/100
                </small>
              </div>

              <div className="panel">
                <h3>Repository languages</h3>
                <p>Files grouped by extension</p>

                <div className="chart">
                  <ResponsiveContainer>
                    <BarChart data={langs}>
                      <XAxis
                        dataKey="name"
                        tick={{ fontSize: 11 }}
                      />

                      <YAxis
                        allowDecimals={false}
                        tick={{ fontSize: 11 }}
                      />

                      <Tooltip />

                      <Bar
                        dataKey="count"
                        fill="#566bd5"
                        radius={[5, 5, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </section>

            <section className="panel">
              <div className="panel-heading">
                <div>
                  <h3>File risk analysis</h3>
                  <p>
                    Risk scores are heuristics, not confirmed defects.
                  </p>
                </div>

                <label className="search">
                  <Search size={15} />

                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search file path…"
                  />
                </label>
              </div>

              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>FILE</th>
                      <th>LOC</th>
                      <th>FUNCTIONS</th>
                      <th>COMPLEXITY</th>
                      <th>DEPENDENCIES</th>
                      <th>RISK</th>
                      <th>SCORE</th>
                    </tr>
                  </thead>

                  <tbody>
                    {filtered.map((fileItem) => (
                      <tr key={fileItem.path}>
                        <td>
                          <FileCode2 size={14} />
                          {fileItem.path}
                        </td>

                        <td>{fileItem.loc}</td>
                        <td>{fileItem.function_count}</td>
                        <td>{fileItem.complexity}</td>
                        <td>{fileItem.dependency_count}</td>

                        <td>
                          <Pill level={fileItem.risk_level} />
                        </td>

                        <td>
                          <b>{fileItem.risk_score}</b>
                        </td>
                      </tr>
                    ))}

                    {!filtered.length && (
                      <tr>
                        <td colSpan={7} className="empty">
                          No analyzed Python files found.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="panel">
              <h3>Static analysis findings</h3>

              <p>
                {summary.findings.length} finding(s) from the enabled
                checks
              </p>

              {summary.findings.length ? (
                summary.findings.map((finding, index) => (
                  <div className="finding" key={index}>
                    <Pill level={finding.severity} />

                    <div>
                      <b>{finding.rule}</b>
                      <p>{finding.message}</p>

                      <small>
                        {finding.file} · line {finding.line}
                      </small>
                    </div>
                  </div>
                ))
              ) : (
                <div className="no-findings">
                  <CheckCircle2 />
                  No findings from the enabled checks.
                </div>
              )}
            </section>
          </>
        ) : (
          <section className="empty-state">
            <div>
              <FolderGit2 size={34} />
            </div>

            <h2>Your repository insights will appear here</h2>

            <p>
              Upload a ZIP archive to see code metrics, risk estimates,
              dependency information and static-analysis findings.
            </p>

            <span>
              <FileCode2 />
              Code metrics
            </span>

            <span>
              <ShieldAlert />
              Risk estimates
            </span>

            <span>
              <Network />
              Dependencies
            </span>
          </section>
        )}

        <footer>
          RepoMind research prototype · Review findings before making
          engineering decisions.
        </footer>
      </main>
    </div>
  );
}
