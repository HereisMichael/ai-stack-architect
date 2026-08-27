import type { FormEvent } from "react";

import {
  ApiError,
  type PhaseOneWorkspaceDto,
  type ProjectDto,
  type RequirementDto,
} from "../../lib/api";
import styles from "./phase-one-panel.module.css";


const FACTS: ReadonlyArray<[
  string,
  keyof RequirementDto,
]> = [
  ["业务场景", "business_scenario"],
  ["峰值并发", "peak_concurrency"],
  ["延迟 SLO", "latency_slo_ms"],
  ["数据分类", "data_classification"],
  ["数据驻留", "data_residency"],
  ["部署边界", "deployment_constraints"],
  ["知识规模", "knowledge_volume"],
  ["预算范围", "budget_range"],
];


interface PhaseOnePanelProps {
  project?: ProjectDto;
  workspace?: PhaseOneWorkspaceDto;
  answerDraft: string;
  onAnswerChange(value: string): void;
  onAnswerSubmit(event: FormEvent<HTMLFormElement>): void;
  answerPending: boolean;
  error: unknown;
  onRefresh(): void;
  refreshing: boolean;
  recoveredRequirementVersion?: number;
  dependencyChecks?: { postgres?: string; redis?: string };
}


function displayValue(value: unknown): string | null {
  if (Array.isArray(value)) {
    return value.length > 0 ? value.join(" · ") : null;
  }
  if (typeof value === "boolean") {
    return value ? "是" : "否";
  }
  if (typeof value === "number") {
    return String(value);
  }
  return typeof value === "string" && value ? value : null;
}


function conflictVersions(error: unknown) {
  if (!(error instanceof ApiError) || error.status !== 409) {
    return null;
  }
  return {
    run: error.currentRunVersion ?? "—",
    requirement: error.currentRequirementVersion ?? "—",
  };
}


function safeErrorLabel(error: unknown): string | null {
  if (error instanceof ApiError && error.status !== 409) {
    return error.code
      ? `操作未完成（${error.code}）。请核对当前状态后重试。`
      : `操作未完成（HTTP ${error.status}）。请稍后重试。`;
  }
  return error instanceof Error && !(error instanceof ApiError)
    ? "操作未完成。请检查服务状态后重试。"
    : null;
}


export function PhaseOnePanel({
  project,
  workspace,
  answerDraft,
  onAnswerChange,
  onAnswerSubmit,
  answerPending,
  error,
  onRefresh,
  refreshing,
  recoveredRequirementVersion,
  dependencyChecks,
}: PhaseOnePanelProps) {
  const run = workspace?.run;
  const requirement = workspace?.requirement;
  const question = workspace?.pending_questions[0];
  const facts = requirement
    ? FACTS.flatMap(([label, key]) => {
        const value = displayValue(requirement[key]);
        return value ? [{ label, value }] : [];
      })
    : [];
  const versions = conflictVersions(error);
  const safeError = safeErrorLabel(error);

  return (
    <section className={styles.panel} aria-labelledby="decision-input-title">
      <header className={styles.heading}>
        <div>
          <p className={styles.eyebrow}>当前决策输入</p>
          <h2 id="decision-input-title">Requirement Revision</h2>
        </div>
        <span
          aria-label={`运行状态：${run?.status ?? "等待中"}`}
          className={`${styles.runState} ${run ? styles.active : ""}`}
          role="status"
        >
          {run?.status ?? "AWAITING"}
        </span>
      </header>

      <div className={styles.revisionRail} aria-label="当前版本坐标">
        <span className={styles.revisionMark} aria-hidden="true">
          R{String(run?.version ?? 0).padStart(2, "0")}
        </span>
        <div>
          <strong>{project?.name ?? "等待建立项目"}</strong>
          <small>{run ? `RUN / ${run.run_id.slice(0, 8)}` : "NO ACTIVE RUN"}</small>
        </div>
        <div className={styles.versionPair}>
          <span>Run v{run?.version ?? "—"}</span>
          <span>Requirement v{requirement?.version ?? "—"}</span>
        </div>
      </div>

      {versions ? (
        <aside className={styles.conflict} role="alert">
          <strong>检测到版本变化</strong>
          <p>
            服务器当前 Run v{versions.run} / Requirement v{versions.requirement}。
            刷新版本后再提交；你的输入已保留。
          </p>
          <button disabled={refreshing} onClick={onRefresh} type="button">
            {refreshing ? "正在刷新" : "刷新当前版本"}
          </button>
        </aside>
      ) : safeError ? (
        <p className={styles.error} role="alert">{safeError}</p>
      ) : null}

      {recoveredRequirementVersion !== undefined ? (
        <p className={styles.recovery} role="status">
          澄清已合并为 Requirement v{recoveredRequirementVersion}
        </p>
      ) : null}

      <section className={styles.preview} aria-labelledby="preview-title">
        <div className={styles.sectionHeading}>
          <h3 id="preview-title">结构化需求预览</h3>
          <span>{requirement?.policy_version ?? "WAITING FOR INPUT"}</span>
        </div>
        {facts.length > 0 ? (
          <dl className={styles.factGrid}>
            {facts.map((fact) => (
              <div key={fact.label}>
                <dt>{fact.label}</dt>
                <dd>{fact.value}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className={styles.empty}>
            提交自然语言需求后，这里会形成可追溯的结构化输入。
          </p>
        )}
      </section>

      {workspace !== undefined && workspace.pending_questions.length > 0 ? (
        <section className={styles.clarification} aria-labelledby="questions-title">
          <div className={styles.sectionHeading}>
            <h3 id="questions-title">关键缺口</h3>
            <span>{workspace.pending_questions.length} QUESTION(S)</span>
          </div>
          <ol className={styles.questionList}>
            {workspace.pending_questions.map((item) => (
              <li key={item.question_id}>
                <strong>{item.text}</strong>
                <p>{item.decision_impact}</p>
                <small>{item.missing_field_keys.join(" · ")}</small>
              </li>
            ))}
          </ol>
          {question ? (
            <form className={styles.answerForm} onSubmit={onAnswerSubmit}>
              <label htmlFor="clarification-answer">
                <span>澄清回答</span>
                <small>身份标记 · DEMO_UNVERIFIED</small>
              </label>
              <textarea
                aria-label="澄清回答"
                id="clarification-answer"
                onChange={(event) => onAnswerChange(event.target.value)}
                placeholder="例如：延迟SLO：700；数据驻留：中国大陆"
                required
                value={answerDraft}
              />
              <button disabled={answerPending} type="submit">
                {answerPending ? "正在合并回答" : "保存回答并继续分析"}
              </button>
            </form>
          ) : null}
        </section>
      ) : requirement ? (
        <p className={styles.readyNote}>
          {run?.status === "RESEARCH"
            ? "关键决策输入已齐备，可以交给研究阶段。"
            : "当前版本没有待回答的关键问题。"}
        </p>
      ) : null}

      {workspace !== undefined && workspace.recent_errors.length > 0 ? (
        <section className={styles.recentErrors} aria-label="最近恢复结果">
          <h3>最近恢复结果</h3>
          {workspace.recent_errors.map((item) => (
            <p key={item.error_id}>{item.code}</p>
          ))}
        </section>
      ) : null}

      <footer className={styles.dependencies}>
        <span>POSTGRES {dependencyChecks?.postgres?.toUpperCase() ?? "—"}</span>
        <span>REDIS {dependencyChecks?.redis?.toUpperCase() ?? "—"}</span>
        <span>API / PHASE 1</span>
      </footer>
    </section>
  );
}
