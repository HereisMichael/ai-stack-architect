import { expect, test, type Page } from "@playwright/test";


const apiBaseUrl =
  process.env.AI_STACK_API_BASE_URL ?? "http://127.0.0.1:18000";


async function createRun(page: Page, tenantId: string, projectName: string) {
  await page.goto("/");
  await expect(page.getByText("系统就绪")).toBeVisible();
  await page.getByLabel("租户标识").fill(tenantId);
  await page.getByLabel("项目名称").fill(projectName);

  const started = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      /\/api\/projects\/[^/]+\/runs$/.test(response.url()),
  );
  await page.getByRole("button", { name: "创建项目并启动运行" }).click();
  const response = await started;
  expect(response.status()).toBe(201);
  const run = (await response.json()) as { run_id: string };
  await expect(page.getByText("Run v1")).toBeVisible();
  return run.run_id;
}


test("completes the clarification loop with visible revision evidence", async ({
  page,
}, testInfo) => {
  const suffix = crypto.randomUUID();
  await createRun(page, `e2e-${suffix}`, `澄清闭环 ${suffix.slice(0, 8)}`);

  await page.getByLabel("需求描述").fill(
    "业务场景：内部助手；峰值并发：30；数据分类：internal；部署边界：private cloud",
  );
  await page.getByRole("button", { name: "分析需求" }).click();

  await expect(page.getByRole("status", { name: "运行状态：CLARIFY" })).toBeVisible();
  await expect(page.getByText("Run v2")).toBeVisible();
  await expect(page.getByText("Requirement v1")).toBeVisible();
  await expect(page.getByText("端到端延迟 SLO 是多少毫秒？")).toBeVisible();
  await expect(page.getByText(/DEMO_UNVERIFIED/)).toBeVisible();

  await page.getByLabel("澄清回答").fill("延迟SLO：700");
  await page.getByRole("button", { name: "保存回答并继续分析" }).click();

  await expect(page.getByRole("status", { name: "运行状态：RESEARCH" })).toBeVisible();
  await expect(page.getByText("Run v3")).toBeVisible();
  await expect(page.getByText("Requirement v2", { exact: true })).toBeVisible();
  await expect(page.getByText(/澄清已合并为 Requirement v2/)).toBeVisible();
  await expect(page.getByText(/DEMO_UNVERIFIED/)).toBeVisible();
  await testInfo.attach("phase-one-research", {
    body: await page.screenshot({ fullPage: true }),
    contentType: "image/png",
  });
});


test("preserves the draft when the server rejects a stale run version", async ({
  page,
  request,
}) => {
  const suffix = crypto.randomUUID();
  const tenantId = `conflict-${suffix}`;
  const runId = await createRun(
    page,
    tenantId,
    `版本保护 ${suffix.slice(0, 8)}`,
  );
  const advanced = await request.post(
    `${apiBaseUrl}/api/runs/${runId}/requirements`,
    {
      headers: { "X-Tenant-ID": tenantId },
      data: {
        command_id: crypto.randomUUID(),
        expected_run_version: 1,
        source_input:
          "业务场景：内部助手；峰值并发：30；延迟SLO：700；数据分类：internal；部署边界：private cloud",
      },
    },
  );
  expect(advanced.ok()).toBeTruthy();

  const preservedDraft = "业务场景：这段输入必须保留";
  await page.getByLabel("需求描述").fill(preservedDraft);
  await page.getByRole("button", { name: "分析需求" }).click();

  const conflict = page.locator("aside[role='alert']");
  await expect(conflict).toContainText("服务器当前 Run v2 / Requirement v1");
  await expect(conflict).toContainText("你的输入已保留");
  await expect(page.getByLabel("需求描述")).toHaveValue(preservedDraft);
  await expect(page.getByRole("button", { name: "刷新当前版本" })).toBeVisible();
});
