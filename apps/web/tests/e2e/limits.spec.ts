import { writeFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { verifyRegistration } from "./helpers";

// Fase 34 (ADR-053): archivos de hasta 50 MB y 1 000 000 de filas. La interfaz anuncia el
// límite, rechaza antes de enviar lo que lo supera y la API ya no corta en 100 000 filas.
const ORIGIN = { Origin: "http://127.0.0.1:3100" };
const MB = 1024 * 1024;

async function register(page: import("@playwright/test").Page) {
  const registration = await page.request.post("/api/v1/auth/register", {
    headers: ORIGIN,
    data: {
      name: "Analista Archivos Grandes",
      email: `grandes-${crypto.randomUUID()}@example.com`,
      password: "Prueba-segura-Grandes-123",
    },
  });
  expect(registration.status()).toBe(201);
  await verifyRegistration(page, registration);
  return (await registration.json()).csrf_token as string;
}

test("La carga anuncia 50 MB y rechaza antes de enviar lo que lo supera", async ({
  page,
}, testInfo) => {
  await register(page);
  await page.goto("/new");
  await expect(page.getByText(/hasta 50 MB/).first()).toBeVisible();
  // Playwright no admite buffers de más de 50 MB: el archivo va al disco de la prueba.
  const huge = testInfo.outputPath("enorme.csv");
  await writeFile(huge, Buffer.alloc(50 * MB + 1, "a"));
  await page.locator('input[type="file"]').first().setInputFiles(huge);
  await expect(page.getByText("como máximo 50 MB")).toBeVisible();

  const modes = page.getByRole("radiogroup", { name: "Cómo traer los datos" });
  await modes
    .getByRole("radio", { name: /Cargar varios archivos relacionados/ })
    .click();
  await expect(
    page.getByText(/50 MB cada uno y 100 MB en total/),
  ).toBeVisible();
  const related = page.getByLabel("Archivos relacionados");
  const parts = [];
  for (const name of ["a.csv", "b.csv", "c.csv"]) {
    const path = testInfo.outputPath(name);
    await writeFile(path, Buffer.alloc(40 * MB, "a"));
    parts.push(path);
  }
  await related.setInputFiles(parts);
  await expect(
    page.getByText("Los archivos juntos no pueden superar 100 MB."),
  ).toBeVisible();
  await expect(
    page
      .getByRole("list", { name: "Archivos seleccionados" })
      .getByRole("listitem"),
  ).toHaveCount(2);
});

test("Un CSV de más de 100 000 filas se carga entero", async ({ page }) => {
  test.setTimeout(240000);
  const csrf = await register(page);
  const headers = { ...ORIGIN, "X-CSRF-Token": csrf };
  const project = await page.request.post("/api/v1/projects", {
    headers: { ...headers, "Idempotency-Key": crypto.randomUUID() },
    data: { name: "Archivo de 150 000 filas" },
  });
  expect(project.status()).toBe(201);
  const projectId = (await project.json()).id as string;
  const lines = ["fecha,region,unidades"];
  for (let i = 0; i < 150000; i++) {
    const day = String((i % 28) + 1).padStart(2, "0");
    lines.push(`2026-03-${day},${["Norte", "Sur", "Este"][i % 3]},${i % 17}`);
  }
  const upload = await page.request.post(
    `/api/v1/projects/${projectId}/imports?file_name=filas.csv`,
    {
      headers: {
        ...headers,
        "Content-Type": "text/csv",
        "Idempotency-Key": crypto.randomUUID(),
      },
      data: Buffer.from(lines.join("\n") + "\n"),
    },
  );
  expect(upload.status()).toBe(202);
  const versionId = (await upload.json()).id as string;
  await expect
    .poll(
      async () =>
        (await (await page.request.get(`/api/v1/versions/${versionId}`)).json())
          .state,
      { timeout: 200000, intervals: [2000] },
    )
    .toBe("succeeded");
  const version = await (
    await page.request.get(`/api/v1/versions/${versionId}`)
  ).json();
  expect(version.row_count).toBe(150000);
});
