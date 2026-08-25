"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiClient,
  type AgentRunDto,
  type PhaseZeroApi,
  type ProjectDto,
} from "../../lib/api";


const defaultApi = new ApiClient(
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000",
);

const architectureLayers = [
  ["SaaS", "业务体验"],
  ["PaaS", "Agent 与 RAG"],
  ["MaaS", "模型服务"],
  ["IaaS", "算力底座"],
] as const;

interface RunResult {
  project: ProjectDto;
  run: AgentRunDto;
}

export function Workbench({ api = defaultApi }: { api?: PhaseZeroApi }) {
  const [tenantId, setTenantId] = useState("demo-tenant");
  const [projectName, setProjectName] = useState("");
  const health = useQuery({
    queryKey: ["phase-zero-health"],
    queryFn: () => api.getHealth(),
    refetchInterval: 30_000,
  });
  const runFlow = useMutation({
    mutationFn: async (): Promise<RunResult> => {
      const project = await api.createProject(tenantId.trim(), projectName.trim());
      const run = await api.startRun(tenantId.trim(), project.project_id);
      return { project, run };
    },
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    runFlow.mutate();
  }

  const isReady = health.data?.status === "ready";
  const result = runFlow.data;

  return (
    <main className="workbench-shell">
      <header className="masthead">
        <a className="wordmark" href="#workspace" aria-label="AI Stack Architect 首页">
          <span aria-hidden="true" className="wordmark-mark">AS</span>
          <span>AI Stack Architect</span>
        </a>
        <div className="system-line" aria-live="polite">
          <span className={`status-light ${isReady ? "is-ready" : ""}`} />
          {health.isPending ? "检查服务" : isReady ? "系统就绪" : "服务未就绪"}
        </div>
        <span className="phase-label">PHASE 00 · FOUNDATION</span>
      </header>

      <section className="blueprint" id="workspace">
        <div className="coordinate coordinate-top">TRACE / 00.01</div>
        <div className="coordinate coordinate-side">ARCHITECTURE WORKBENCH</div>

        <section className="briefing" aria-labelledby="page-title">
          <p className="eyebrow">解决方案架构工作台</p>
          <h1 id="page-title">
            从一个项目，
            <span>启动可追踪的架构决策。</span>
          </h1>
          <p className="intro">
            阶段 0 建立最小闭环：确认基础设施健康，创建租户项目，启动一个处于
            <code>INTAKE</code> 的 Agent Run。
          </p>

          <form className="project-form" onSubmit={handleSubmit}>
            <label>
              <span>租户标识</span>
              <input
                autoComplete="organization"
                maxLength={128}
                onChange={(event) => setTenantId(event.target.value)}
                required
                value={tenantId}
              />
            </label>
            <label>
              <span>项目名称</span>
              <input
                autoComplete="off"
                maxLength={200}
                onChange={(event) => setProjectName(event.target.value)}
                placeholder="例如：企业 RAG 架构"
                required
                value={projectName}
              />
            </label>
            <button disabled={runFlow.isPending} type="submit">
              <span>{runFlow.isPending ? "正在建立运行" : "创建项目并启动运行"}</span>
              <span aria-hidden="true">→</span>
            </button>
          </form>

          {runFlow.isError ? (
            <p className="error-message" role="alert">
              {runFlow.error.message}，请检查服务状态后重试。
            </p>
          ) : null}
        </section>

        <section className="trace-board" aria-labelledby="trace-title">
          <div className="trace-heading">
            <div>
              <p className="eyebrow">实时结构轨迹</p>
              <h2 id="trace-title">Architecture Trace</h2>
            </div>
            <span
              aria-label={`运行状态：${result?.run.status ?? "等待中"}`}
              className={`run-state ${result ? "is-active" : ""}`}
              role="status"
            >
              {result?.run.status ?? "AWAITING"}
            </span>
          </div>

          <ol className="layer-trace" aria-label="四层架构范围">
            {architectureLayers.map(([layer, meaning], index) => (
              <li className={result ? "is-traced" : ""} key={layer}>
                <span className="trace-node" aria-hidden="true" />
                <strong>{layer}</strong>
                <small>{meaning}</small>
                <span className="layer-index">0{index + 1}</span>
              </li>
            ))}
          </ol>

          <div className="run-card" aria-live="polite">
            {result ? (
              <>
                <p className="run-card-label">ACTIVE PROJECT</p>
                <h3>{result.project.name}</h3>
                <dl>
                  <div>
                    <dt>PROJECT</dt>
                    <dd>{result.project.project_id.slice(0, 8)}</dd>
                  </div>
                  <div>
                    <dt>RUN</dt>
                    <dd>{result.run.run_id.slice(0, 8)}</dd>
                  </div>
                  <div>
                    <dt>VERSION</dt>
                    <dd>v{result.run.version}</dd>
                  </div>
                </dl>
                <div className="intake-line">
                  <span className="pulse" aria-hidden="true" />
                  <span>INTAKE</span>
                  <small>等待阶段 1 接入需求分析状态机</small>
                </div>
              </>
            ) : (
              <div className="empty-run">
                <span className="crosshair" aria-hidden="true" />
                <p>尚未建立运行</p>
                <small>填写左侧项目资料，系统会生成第一条可追踪记录。</small>
              </div>
            )}
          </div>

          <footer className="dependency-strip">
            <span>POSTGRES {health.data?.checks.postgres?.toUpperCase() ?? "—"}</span>
            <span>REDIS {health.data?.checks.redis?.toUpperCase() ?? "—"}</span>
            <span>API / V1</span>
          </footer>
        </section>
      </section>
    </main>
  );
}
