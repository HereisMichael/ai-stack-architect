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
});
