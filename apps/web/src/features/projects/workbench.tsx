"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";

import {
  ApiClient,
  type AgentRunDto,
  type PhaseOneApi,
  type PhaseOneWorkspaceDto,
  type ProjectDto,
  type SubmitClarificationCommand,
  type SubmitRequirementCommand,
} from "../../lib/api";
import { PhaseOnePanel } from "./phase-one-panel";
import styles from "./workbench.module.css";


const defaultApi = new ApiClient(
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000",
);

const defaultCommandId = () => crypto.randomUUID();


interface RunResult {
  project: ProjectDto;
  run: AgentRunDto;
}

interface StableCommand {
  key: string;
  id: string;
}

interface StableCommandRef {
  current: StableCommand | null;
}

interface WorkbenchProps {
  api?: PhaseOneApi;
  createCommandId?: () => string;
}


function commandIdFor(
  ref: StableCommandRef,
  key: string,
  createCommandId: () => string,
): string {
  if (ref.current?.key === key) {
    return ref.current.id;
  }
  const id = createCommandId();
  ref.current = { key, id };
  return id;
}


export function Workbench({
  api = defaultApi,
  createCommandId = defaultCommandId,
}: WorkbenchProps) {
  const queryClient = useQueryClient();
  const [tenantId, setTenantId] = useState("demo-tenant");
  const [projectName, setProjectName] = useState("");
  const [requirementDraft, setRequirementDraft] = useState("");
  const [answerDraft, setAnswerDraft] = useState("");
  const requirementCommand = useRef<StableCommand | null>(null);
  const answerCommand = useRef<StableCommand | null>(null);

  const health = useQuery({
    queryKey: ["service-health"],
    queryFn: () => api.getHealth(),
    refetchInterval: 30_000,
  });
  const runFlow = useMutation({
    mutationFn: async ({
      tenant,
      name,
    }: {
      tenant: string;
      name: string;
    }): Promise<RunResult> => {
      const project = await api.createProject(tenant, name);
      const run = await api.startRun(tenant, project.project_id);
      return { project, run };
    },
    onSuccess: () => {
      requirementCommand.current = null;
      answerCommand.current = null;
      setRequirementDraft("");
      setAnswerDraft("");
    },
  });
  const result = runFlow.data;
  const workspaceKey = [
    "phase-one-workspace",
    result?.run.tenant_id,
    result?.run.run_id,
  ] as const;
  const workspace = useQuery({
    queryKey: workspaceKey,
    enabled: Boolean(result),
    queryFn: (): Promise<PhaseOneWorkspaceDto> => {
      if (!result) {
        return Promise.reject(new Error("No active run"));
      }
      return api.getWorkspace(result.run.tenant_id, result.run.run_id);
    },
  });
  const requirementFlow = useMutation({
    mutationFn: ({
      tenant,
      runId,
      command,
    }: {
      tenant: string;
      runId: string;
      command: SubmitRequirementCommand;
    }) => api.submitRequirement(tenant, runId, command),
    onSuccess: (nextWorkspace) => {
      queryClient.setQueryData(workspaceKey, nextWorkspace);
    },
  });
  const answerFlow = useMutation({
    mutationFn: ({
      tenant,
      runId,
      command,
    }: {
      tenant: string;
      runId: string;
      command: SubmitClarificationCommand;
    }) => api.resumeRun(tenant, runId, command),
    onSuccess: (nextWorkspace) => {
      queryClient.setQueryData(workspaceKey, nextWorkspace);
      setAnswerDraft("");
    },
  });

  function handleStart(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    runFlow.mutate({
      tenant: tenantId.trim(),
      name: projectName.trim(),
    });
  }

  function handleRequirement(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const current = workspace.data;
    if (!current || !result) {
      return;
    }
    const source = requirementDraft.trim();
    const commandId = commandIdFor(
      requirementCommand,
      `${result.run.run_id}:${source}`,
      createCommandId,
    );
    requirementFlow.mutate({
      tenant: result.run.tenant_id,
      runId: result.run.run_id,
      command: {
        command_id: commandId,
        expected_run_version: current.run.version,
        source_input: source,
      },
    });
  }

  function handleAnswer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const current = workspace.data;
    const question = current?.pending_questions[0];
    const requirement = current?.requirement;
    if (!current || !question || !requirement || !result) {
      return;
    }
    const answer = answerDraft.trim();
    const commandId = commandIdFor(
      answerCommand,
      `${question.question_id}:${answer}`,
      createCommandId,
    );
    answerFlow.mutate({
      tenant: result.run.tenant_id,
      runId: result.run.run_id,
      command: {
        command_id: commandId,
        expected_run_version: current.run.version,
        base_requirement_version: requirement.version,
        question_id: question.question_id,
        answer,
      },
    });
  }

  function handleRefresh() {
    void workspace.refetch().then(() => {
      requirementFlow.reset();
      answerFlow.reset();
    });
  }

  const currentWorkspace = workspace.data;
  const phaseOneError =
    requirementFlow.error ?? answerFlow.error ?? workspace.error;
  const isReady = health.data?.status === "ready";
  const canSubmitRequirement = currentWorkspace?.run.status === "INTAKE";

  return (
    <main className={styles.shell}>
      <header className={styles.masthead}>
        <a className={styles.wordmark} href="#workspace" aria-label="AI Stack Architect 首页">
          <span aria-hidden="true" className={styles.wordmarkMark}>AS</span>
          <span>AI Stack Architect</span>
        </a>
        <div className={styles.systemLine} aria-live="polite">
          <span className={`${styles.statusLight} ${isReady ? styles.ready : ""}`} />
          {health.isPending ? "检查服务" : isReady ? "系统就绪" : "服务未就绪"}
        </div>
        <span className={styles.phaseLabel}>PHASE 01 · REQUIREMENTS</span>
      </header>

      <section className={styles.blueprint} id="workspace">
        <section className={styles.inputDeck} aria-labelledby="page-title">
          <p className={styles.eyebrow}>解决方案架构工作台</p>
          <h1 id="page-title">
            把业务表达，
            <span>校准成决策输入。</span>
          </h1>
          <p className={styles.intro}>
            建立运行后提交自然语言需求。系统只追问会改变方案、容量或部署边界的关键缺口，
            并用双版本保护每次修改。
          </p>

          <form className={styles.projectForm} onSubmit={handleStart}>
            <label>
              <span>租户标识</span>
              <input
                autoComplete="organization"
                disabled={Boolean(result)}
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
                disabled={Boolean(result)}
                maxLength={200}
                onChange={(event) => setProjectName(event.target.value)}
                placeholder="例如：企业 RAG 架构"
                required
                value={projectName}
              />
            </label>
            <button disabled={runFlow.isPending || Boolean(result)} type="submit">
              <span>{runFlow.isPending ? "正在建立运行" : result ? "运行已建立" : "创建项目并启动运行"}</span>
              <span aria-hidden="true">→</span>
            </button>
          </form>

          {runFlow.isError ? (
            <p className={styles.error} role="alert">
              {runFlow.error.message}，请检查服务状态后重试。
            </p>
          ) : null}

          {result && currentWorkspace ? (
            <form className={styles.requirementForm} onSubmit={handleRequirement}>
              <div className={styles.formHeading}>
                <label htmlFor="requirement-draft">需求描述</label>
                <span>COMMAND / VERSION PROTECTED</span>
              </div>
              <textarea
                id="requirement-draft"
                maxLength={12_000}
                onChange={(event) => setRequirementDraft(event.target.value)}
                placeholder="描述业务场景、峰值并发、延迟目标、数据分类与部署边界……"
                required
                value={requirementDraft}
              />
              <button
                disabled={requirementFlow.isPending || !canSubmitRequirement}
                type="submit"
              >
                {requirementFlow.isPending
                  ? "正在分析需求"
                  : canSubmitRequirement
                    ? "分析需求"
                    : "需求输入已锁定"}
              </button>
            </form>
          ) : result ? (
            <p className={styles.loading}>正在载入需求工作区……</p>
          ) : null}
        </section>

        <PhaseOnePanel
          answerDraft={answerDraft}
          answerPending={answerFlow.isPending}
          dependencyChecks={health.data?.checks}
          error={phaseOneError}
          onAnswerChange={setAnswerDraft}
          onAnswerSubmit={handleAnswer}
          onRefresh={handleRefresh}
          project={result?.project}
          recoveredRequirementVersion={answerFlow.data?.requirement?.version}
          refreshing={workspace.isFetching}
          workspace={currentWorkspace}
        />
      </section>
    </main>
  );
}
