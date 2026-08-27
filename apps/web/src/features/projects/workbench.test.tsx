import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import {
  ApiError,
  type PhaseOneApi,
  type PhaseOneWorkspaceDto,
} from "../../lib/api";
import { Workbench } from "./workbench";


const PROJECT_ID = "11111111-1111-4111-8111-111111111111";
const RUN_ID = "22222222-2222-4222-8222-222222222222";
const REQUIREMENT_ID = "33333333-3333-4333-8333-333333333333";
const QUESTION_ID = "44444444-4444-4444-8444-444444444444";


function workspace(
  status: "INTAKE" | "CLARIFY" | "RESEARCH",
  runVersion: number,
  requirementVersion?: number,
): PhaseOneWorkspaceDto {
  const requirementId = requirementVersion ? REQUIREMENT_ID : null;
  const question = {
    question_id: QUESTION_ID,
    requirement_version_id: REQUIREMENT_ID,
    missing_field_keys: ["latency_slo_ms"],
    text: "端到端延迟 SLO 是多少毫秒？",
    decision_impact: "延迟目标约束模型、检索链路与容量余量。",
  };
  const isClarifying = status === "CLARIFY";
  return {
    run: {
      run_id: RUN_ID,
      project_id: PROJECT_ID,
      tenant_id: "tenant-a",
      status,
      version: runVersion,
      requirement_version_id: requirementId,
      created_at: "2026-08-25T08:01:00Z",
      updated_at: "2026-08-25T08:02:00Z",
    },
    requirement: requirementVersion
      ? {
          requirement_version_id: REQUIREMENT_ID,
          project_id: PROJECT_ID,
          tenant_id: "tenant-a",
          version: requirementVersion,
          parent_version_id: requirementVersion > 1 ? "parent-version" : null,
          source_answer_id: requirementVersion > 1 ? "answer-id" : null,
          source_kind:
            requirementVersion > 1 ? "CLARIFICATION" : "ORIGINAL_INPUT",
          policy_version: "phase1-v1",
          business_scenario: "Internal assistant",
          user_count: null,
          peak_concurrency: 30,
          latency_slo_ms: isClarifying ? null : 700,
          availability_target: null,
          model_preferences: [],
          min_context_tokens: null,
          knowledge_volume: null,
          daily_query_volume: null,
          data_classification: "internal",
          data_residency: null,
          deployment_constraints: ["private cloud"],
          domestic_stack_required: null,
          budget_range: null,
          budget_period: null,
          hard_constraints: [],
          soft_preferences: [],
          assumptions: [],
          missing_critical_fields: isClarifying ? ["latency_slo_ms"] : [],
          clarifying_questions: isClarifying ? [question] : [],
          redacted_source_input: "Build an internal assistant.",
          created_at: "2026-08-25T08:02:00Z",
        }
      : null,
    pending_questions: isClarifying ? [question] : [],
    recent_errors: [],
    clarification_identity_trust:
      requirementVersion && requirementVersion > 1 ? "DEMO_UNVERIFIED" : null,
  };
}


function createApi(): PhaseOneApi {
  return {
    getHealth: vi.fn().mockResolvedValue({
      status: "ready",
      checks: { postgres: "ok", redis: "ok" },
    }),
    createProject: vi.fn().mockResolvedValue({
      project_id: PROJECT_ID,
      tenant_id: "tenant-a",
      name: "企业 RAG 架构",
      version: 1,
      created_at: "2026-08-25T08:00:00Z",
    }),
    startRun: vi.fn().mockResolvedValue(workspace("INTAKE", 1).run),
    getWorkspace: vi.fn().mockResolvedValue(workspace("INTAKE", 1)),
    submitRequirement: vi.fn().mockResolvedValue(workspace("RESEARCH", 2, 1)),
    resumeRun: vi.fn().mockResolvedValue(workspace("RESEARCH", 3, 2)),
  };
}


function renderWorkbench(api: PhaseOneApi, commandIds: string[] = []) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  let index = 0;
  return render(
    <QueryClientProvider client={queryClient}>
      <Workbench
        api={api}
        createCommandId={() => commandIds[index++] ?? crypto.randomUUID()}
      />
    </QueryClientProvider>,
  );
}


async function startRun(api: PhaseOneApi) {
  const user = userEvent.setup();
  await screen.findByText("系统就绪");
  await user.clear(screen.getByLabelText("租户标识"));
  await user.type(screen.getByLabelText("租户标识"), "tenant-a");
  await user.type(screen.getByLabelText("项目名称"), "企业 RAG 架构");
  await user.click(screen.getByRole("button", { name: "创建项目并启动运行" }));
  await screen.findByLabelText("需求描述");
  expect(api.startRun).toHaveBeenCalledWith("tenant-a", PROJECT_ID);
  return user;
}


describe("Workbench", () => {
  it("creates a project, starts a run, and reveals the intake workspace", async () => {
    const api = createApi();
    renderWorkbench(api);

    await startRun(api);

    expect(screen.getByText("企业 RAG 架构")).toBeInTheDocument();
    expect(
      screen.getByRole("status", { name: "运行状态：INTAKE" }),
    ).toHaveTextContent("INTAKE");
    expect(api.createProject).toHaveBeenCalledWith("tenant-a", "企业 RAG 架构");
  });

  it("explains how to recover when project creation fails", async () => {
    const user = userEvent.setup();
    const api = createApi();
    vi.mocked(api.createProject).mockRejectedValueOnce(
      new Error("请求失败（HTTP 503）"),
    );
    renderWorkbench(api);

    await user.type(screen.getByLabelText("项目名称"), "企业 RAG 架构");
    await user.click(screen.getByRole("button", { name: "创建项目并启动运行" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "请求失败（HTTP 503），请检查服务状态后重试。",
    );
  });

  it("takes a complete requirement directly to a versioned research input", async () => {
    const api = createApi();
    const commandId = "55555555-5555-4555-8555-555555555555";
    renderWorkbench(api, [commandId]);
    const user = await startRun(api);

    await user.type(
      screen.getByLabelText("需求描述"),
      "Build an internal assistant.",
    );
    await user.click(screen.getByRole("button", { name: "分析需求" }));

    expect(
      await screen.findByRole("status", { name: "运行状态：RESEARCH" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Run v2")).toBeInTheDocument();
    expect(screen.getByText("Requirement v1")).toBeInTheDocument();
    expect(screen.getByText("Internal assistant")).toBeInTheDocument();
    expect(api.submitRequirement).toHaveBeenCalledWith("tenant-a", RUN_ID, {
      command_id: commandId,
      expected_run_version: 1,
      source_input: "Build an internal assistant.",
    });
  });

  it("shows a critical question and merges its answer into a new version", async () => {
    const api = createApi();
    vi.mocked(api.submitRequirement).mockResolvedValueOnce(
      workspace("CLARIFY", 2, 1),
    );
    const requirementCommand = "55555555-5555-4555-8555-555555555555";
    const answerCommand = "66666666-6666-4666-8666-666666666666";
    renderWorkbench(api, [requirementCommand, answerCommand]);
    const user = await startRun(api);

    await user.type(screen.getByLabelText("需求描述"), "Internal assistant");
    await user.click(screen.getByRole("button", { name: "分析需求" }));
    expect(
      await screen.findByText("端到端延迟 SLO 是多少毫秒？"),
    ).toBeInTheDocument();
    expect(screen.getByText(/DEMO_UNVERIFIED/)).toBeInTheDocument();

    await user.type(screen.getByLabelText("澄清回答"), "延迟SLO：700");
    await user.click(screen.getByRole("button", { name: "保存回答并继续分析" }));

    expect(await screen.findByText(/澄清已合并为 Requirement v2/)).toBeInTheDocument();
    expect(screen.getByText(/DEMO_UNVERIFIED/)).toBeInTheDocument();
    expect(screen.getByText("Run v3")).toBeInTheDocument();
    expect(api.resumeRun).toHaveBeenCalledWith("tenant-a", RUN_ID, {
      command_id: answerCommand,
      expected_run_version: 2,
      base_requirement_version: 1,
      question_id: QUESTION_ID,
      answer: "延迟SLO：700",
    });
  });

  it("preserves the draft and stable command id on a version conflict", async () => {
    const api = createApi();
    vi.mocked(api.submitRequirement).mockRejectedValue(
      new ApiError(409, {
        code: "RUN_VERSION_CONFLICT",
        current_run_version: 3,
        current_requirement_version: 2,
      }),
    );
    const commandId = "55555555-5555-4555-8555-555555555555";
    renderWorkbench(api, [commandId, "should-not-be-used"]);
    const user = await startRun(api);
    const draft = "Contact alice@example.com about the assistant";
    const input = screen.getByLabelText("需求描述");

    await user.type(input, draft);
    await user.click(screen.getByRole("button", { name: "分析需求" }));
    const alert = await screen.findByRole("alert");

    expect(alert).toHaveTextContent("服务器当前 Run v3 / Requirement v2");
    expect(within(alert).queryByText(/alice@example.com/)).not.toBeInTheDocument();
    expect(input).toHaveValue(draft);
    await user.click(screen.getByRole("button", { name: "分析需求" }));
    expect(vi.mocked(api.submitRequirement).mock.calls[1][2].command_id).toBe(
      commandId,
    );
  });
});
