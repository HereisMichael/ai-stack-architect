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
  status: "INTAKE";
  version: number;
  created_at: string;
  updated_at: string;
}

export interface PhaseZeroApi {
  getHealth(): Promise<HealthDto>;
  createProject(tenantId: string, name: string): Promise<ProjectDto>;
  startRun(tenantId: string, projectId: string): Promise<AgentRunDto>;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number) {
    super(`请求失败（HTTP ${status}）`);
    this.name = "ApiError";
    this.status = status;
  }
}

export class ApiClient implements PhaseZeroApi {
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

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, init);
    if (!response.ok) {
      throw new ApiError(response.status);
    }
    return (await response.json()) as T;
  }
}
