import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { PhaseZeroApi } from "../../lib/api";
import { Workbench } from "./workbench";


function renderWorkbench(api: PhaseZeroApi) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <Workbench api={api} />
    </QueryClientProvider>,
  );
}


function createApi(): PhaseZeroApi {
  return {
    getHealth: vi.fn().mockResolvedValue({
      status: "ready",
      checks: { postgres: "ok", redis: "ok" },
    }),
    createProject: vi.fn().mockResolvedValue({
      project_id: "11111111-1111-4111-8111-111111111111",
      tenant_id: "tenant-a",
      name: "企业 RAG 架构",
      version: 1,
      created_at: "2026-08-25T08:00:00Z",
    }),
    startRun: vi.fn().mockResolvedValue({
      run_id: "22222222-2222-4222-8222-222222222222",
      project_id: "11111111-1111-4111-8111-111111111111",
      tenant_id: "tenant-a",
      status: "INTAKE",
      version: 1,
      created_at: "2026-08-25T08:01:00Z",
      updated_at: "2026-08-25T08:01:00Z",
    }),
  };
}


describe("Workbench", () => {
  it("creates a project, starts a run, and reveals the intake trace", async () => {
    const user = userEvent.setup();
    const api = createApi();
    renderWorkbench(api);

    expect(await screen.findByText("系统就绪")).toBeInTheDocument();
    await user.clear(screen.getByLabelText("租户标识"));
    await user.type(screen.getByLabelText("租户标识"), "tenant-a");
    await user.type(screen.getByLabelText("项目名称"), "企业 RAG 架构");
    await user.click(screen.getByRole("button", { name: "创建项目并启动运行" }));

    expect(await screen.findByText("企业 RAG 架构")).toBeInTheDocument();
    expect(
      screen.getByRole("status", { name: "运行状态：INTAKE" }),
    ).toHaveTextContent("INTAKE");
    expect(api.createProject).toHaveBeenCalledWith("tenant-a", "企业 RAG 架构");
    expect(api.startRun).toHaveBeenCalledWith(
      "tenant-a",
      "11111111-1111-4111-8111-111111111111",
    );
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
});
