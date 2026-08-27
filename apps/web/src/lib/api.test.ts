import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiClient, ApiError } from "./api";


describe("ApiClient", () => {
  afterEach(() => vi.restoreAllMocks());

  it("sends the tenant header and starts an empty run", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            project_id: "11111111-1111-4111-8111-111111111111",
            tenant_id: "tenant-a",
            name: "Enterprise RAG",
            version: 1,
            created_at: "2026-08-25T08:00:00Z",
          }),
          { status: 201 },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            run_id: "22222222-2222-4222-8222-222222222222",
            project_id: "11111111-1111-4111-8111-111111111111",
            tenant_id: "tenant-a",
            status: "INTAKE",
            version: 1,
            created_at: "2026-08-25T08:01:00Z",
            updated_at: "2026-08-25T08:01:00Z",
          }),
          { status: 201 },
        ),
      );

    const client = new ApiClient("http://api.test/");
    const project = await client.createProject("tenant-a", "Enterprise RAG");
    const run = await client.startRun("tenant-a", project.project_id);

    expect(run.status).toBe("INTAKE");
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "http://api.test/api/projects",
      expect.objectContaining({
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Tenant-ID": "tenant-a",
        },
      }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      `http://api.test/api/projects/${project.project_id}/runs`,
      expect.objectContaining({
        method: "POST",
        headers: { "X-Tenant-ID": "tenant-a" },
      }),
    );
  });

  it("turns an untrusted API response into a controlled status error", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Project not found" }), {
        status: 404,
        headers: { "Content-Type": "application/json" },
      }),
    );

    const client = new ApiClient("http://api.test");

    const request = client.startRun(
      "tenant-a",
      "11111111-1111-4111-8111-111111111111",
    );

    await expect(request).rejects.toEqual(
      expect.objectContaining<ApiError>({
        name: "ApiError",
        status: 404,
        message: "请求失败（HTTP 404）",
      }),
    );
    await expect(request).rejects.not.toThrow("Project not found");
  });

  it("calls the three phase one capabilities with stable command payloads", async () => {
    const workspace = {
      run: {
        run_id: "22222222-2222-4222-8222-222222222222",
        project_id: "11111111-1111-4111-8111-111111111111",
        tenant_id: "tenant-a",
        status: "CLARIFY",
        version: 2,
        requirement_version_id: "33333333-3333-4333-8333-333333333333",
        created_at: "2026-08-25T08:01:00Z",
        updated_at: "2026-08-25T08:02:00Z",
      },
      requirement: null,
      pending_questions: [],
      recent_errors: [],
    };
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async () =>
        new Response(JSON.stringify(workspace), { status: 200 }),
      );
    const client = new ApiClient("http://api.test");
    const requirementCommand = {
      command_id: "44444444-4444-4444-8444-444444444444",
      expected_run_version: 1,
      source_input: "Build an internal assistant.",
    };
    const clarificationCommand = {
      command_id: "55555555-5555-4555-8555-555555555555",
      expected_run_version: 2,
      base_requirement_version: 1,
      question_id: "66666666-6666-4666-8666-666666666666",
      answer: "The latency target is 700 ms.",
    };

    await client.submitRequirement("tenant-a", workspace.run.run_id, requirementCommand);
    await client.getWorkspace("tenant-a", workspace.run.run_id);
    await client.resumeRun("tenant-a", workspace.run.run_id, clarificationCommand);

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      `http://api.test/api/runs/${workspace.run.run_id}/requirements`,
      expect.objectContaining({
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Tenant-ID": "tenant-a",
        },
        body: JSON.stringify(requirementCommand),
      }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      `http://api.test/api/runs/${workspace.run.run_id}/workspace`,
      expect.objectContaining({ headers: { "X-Tenant-ID": "tenant-a" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      3,
      `http://api.test/api/runs/${workspace.run.run_id}/resume`,
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify(clarificationCommand),
      }),
    );
  });

  it("keeps structured conflict metadata but never trusts the server message", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          code: "RUN_VERSION_CONFLICT",
          message: "secret input from an unsafe upstream",
          current_run_version: 3,
          current_requirement_version: 2,
        }),
        { status: 409, headers: { "Content-Type": "application/json" } },
      ),
    );
    const client = new ApiClient("http://api.test");

    const request = client.submitRequirement(
      "tenant-a",
      "22222222-2222-4222-8222-222222222222",
      {
        command_id: "44444444-4444-4444-8444-444444444444",
        expected_run_version: 1,
        source_input: "private source input",
      },
    );

    await expect(request).rejects.toMatchObject({
      status: 409,
      code: "RUN_VERSION_CONFLICT",
      currentRunVersion: 3,
      currentRequirementVersion: 2,
      message: "请求失败（HTTP 409）",
    });
    await expect(request).rejects.not.toThrow("secret input");
  });
});
