export type DependencyStatus = "ok" | "error";

export interface HealthDto {
  status: "ready" | "not_ready";
  checks: {
    postgres: DependencyStatus;
    redis: DependencyStatus;
  };
}

export interface ProjectDto {
  project_id: string;
  tenant_id: string;
  name: string;
  version: number;
  created_at: string;
}

export interface AgentRunDto {
  run_id: string;
  project_id: string;
  tenant_id: string;
  status: "INTAKE" | "CLARIFY" | "RESEARCH";
  version: number;
  requirement_version_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ClarifyingQuestionDto {
  question_id: string;
  requirement_version_id: string;
  missing_field_keys: string[];
  text: string;
  decision_impact: string;
}

export interface RequirementDto {
  requirement_version_id: string;
  project_id: string;
  tenant_id: string;
  version: number;
  parent_version_id: string | null;
  source_answer_id: string | null;
  source_kind: "ORIGINAL_INPUT" | "CLARIFICATION";
  policy_version: string;
  business_scenario: string | null;
  user_count: number | null;
  peak_concurrency: number | null;
  latency_slo_ms: number | null;
  availability_target: number | null;
  model_preferences: string[];
  min_context_tokens: number | null;
  knowledge_volume: string | null;
  daily_query_volume: number | null;
  data_classification: string | null;
  data_residency: string | null;
  deployment_constraints: string[];
  domestic_stack_required: boolean | null;
  budget_range: string | null;
  budget_period: string | null;
  hard_constraints: string[];
  soft_preferences: string[];
  assumptions: string[];
  missing_critical_fields: string[];
  clarifying_questions: ClarifyingQuestionDto[];
  redacted_source_input: string;
  created_at: string;
}

export interface RunErrorDto {
  error_id: string;
  run_id: string;
  command_id: string | null;
  project_id: string;
  tenant_id: string;
  code: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface PhaseOneWorkspaceDto {
  run: AgentRunDto;
  requirement: RequirementDto | null;
  pending_questions: ClarifyingQuestionDto[];
  recent_errors: RunErrorDto[];
  clarification_identity_trust: "DEMO_UNVERIFIED" | null;
}

export interface SubmitRequirementCommand {
  command_id: string;
  expected_run_version: number;
  source_input: string;
}

export interface SubmitClarificationCommand {
  command_id: string;
  expected_run_version: number;
  base_requirement_version: number;
  question_id: string;
  answer: string;
}

export interface PhaseZeroApi {
  getHealth(): Promise<HealthDto>;
  createProject(tenantId: string, name: string): Promise<ProjectDto>;
  startRun(tenantId: string, projectId: string): Promise<AgentRunDto>;
}

export interface PhaseOneApi extends PhaseZeroApi {
  submitRequirement(
    tenantId: string,
    runId: string,
    command: SubmitRequirementCommand,
  ): Promise<PhaseOneWorkspaceDto>;
  getWorkspace(tenantId: string, runId: string): Promise<PhaseOneWorkspaceDto>;
  resumeRun(
    tenantId: string,
    runId: string,
    command: SubmitClarificationCommand,
  ): Promise<PhaseOneWorkspaceDto>;
}

interface ApiErrorEnvelope {
  code?: string;
  current_run_version?: number;
  current_requirement_version?: number | null;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;
  readonly currentRunVersion?: number;
  readonly currentRequirementVersion?: number | null;

  constructor(status: number, envelope?: ApiErrorEnvelope) {
    super(`请求失败（HTTP ${status}）`);
    this.name = "ApiError";
    this.status = status;
    this.code = envelope?.code;
    this.currentRunVersion = envelope?.current_run_version;
    this.currentRequirementVersion = envelope?.current_requirement_version;
  }
}

export class ApiClient implements PhaseOneApi {
  private readonly baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl.replace(/\/$/, "");
  }

  async getHealth(): Promise<HealthDto> {
    return this.request<HealthDto>("/api/health/ready");
  }

  async createProject(tenantId: string, name: string): Promise<ProjectDto> {
    return this.request<ProjectDto>("/api/projects", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Tenant-ID": tenantId,
      },
      body: JSON.stringify({ name }),
    });
  }

  async startRun(tenantId: string, projectId: string): Promise<AgentRunDto> {
    return this.request<AgentRunDto>(`/api/projects/${projectId}/runs`, {
      method: "POST",
      headers: { "X-Tenant-ID": tenantId },
    });
  }

  async submitRequirement(
    tenantId: string,
    runId: string,
    command: SubmitRequirementCommand,
  ): Promise<PhaseOneWorkspaceDto> {
    return this.request<PhaseOneWorkspaceDto>(
      `/api/runs/${runId}/requirements`,
      this.commandRequest(tenantId, command),
    );
  }

  async getWorkspace(
    tenantId: string,
    runId: string,
  ): Promise<PhaseOneWorkspaceDto> {
    return this.request<PhaseOneWorkspaceDto>(`/api/runs/${runId}/workspace`, {
      headers: { "X-Tenant-ID": tenantId },
    });
  }

  async resumeRun(
    tenantId: string,
    runId: string,
    command: SubmitClarificationCommand,
  ): Promise<PhaseOneWorkspaceDto> {
    return this.request<PhaseOneWorkspaceDto>(
      `/api/runs/${runId}/resume`,
      this.commandRequest(tenantId, command),
    );
  }

  private commandRequest(
    tenantId: string,
    command: SubmitRequirementCommand | SubmitClarificationCommand,
  ): RequestInit {
    return {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Tenant-ID": tenantId,
      },
      body: JSON.stringify(command),
    };
  }

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, init);
    if (!response.ok) {
      throw new ApiError(response.status, await this.safeError(response));
    }
    return (await response.json()) as T;
  }

  private async safeError(response: Response): Promise<ApiErrorEnvelope> {
    try {
      const payload = (await response.json()) as Record<string, unknown>;
      return {
        code: typeof payload.code === "string" ? payload.code : undefined,
        current_run_version:
          typeof payload.current_run_version === "number"
            ? payload.current_run_version
            : undefined,
        current_requirement_version:
          typeof payload.current_requirement_version === "number" ||
          payload.current_requirement_version === null
            ? payload.current_requirement_version
            : undefined,
      };
    } catch {
      return {};
    }
  }
}
