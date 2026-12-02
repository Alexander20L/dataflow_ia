import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import { expect, type APIResponse, type Page } from "@playwright/test";

/** Fase 35: el último código enviado a una dirección (buzón en disco de la API de pruebas). */
export async function emailCode(
  address: string,
  subject?: string,
): Promise<string> {
  const outbox = process.env.DATAFLOW_E2E_OUTBOX;
  if (!outbox)
    throw new Error("Falta DATAFLOW_E2E_OUTBOX (playwright.config.ts).");
  for (let attempt = 0; attempt < 50; attempt++) {
    let names: string[] = [];
    try {
      names = (await readdir(outbox)).filter((n) => n.endsWith(".json")).sort();
    } catch {
      names = [];
    }
    for (const name of names.reverse()) {
      const message = JSON.parse(
        await readFile(path.join(outbox, name), "utf8"),
      ) as { to: string; subject: string; text: string };
      if (message.to.toLowerCase() !== address.toLowerCase()) continue;
      if (subject && !message.subject.includes(subject)) continue;
      const code = /\b(\d{6})\b/.exec(message.text)?.[1];
      if (code) return code;
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error(`No llegó el código de verificación a ${address}.`);
}

/** Fase 35: verifica por la API la cuenta recién registrada con `page.request`. */
export async function verifyRegistration(
  page: Page,
  registration: APIResponse,
) {
  const body = (await registration.json()) as {
    csrf_token: string;
    user: { email: string };
  };
  const verified = await page.request.post("/api/v1/auth/email-verification", {
    headers: {
      Origin: "http://127.0.0.1:3100",
      "X-CSRF-Token": body.csrf_token,
    },
    data: { code: await emailCode(body.user.email) },
  });
  expect(verified.status()).toBe(200);
}

/** Fase 35: tras registrarse desde la pantalla, escribe el código recibido. */
export async function verifyOnScreen(page: Page, address: string) {
  await expect(
    page.getByRole("heading", { name: "Verifica tu correo" }),
  ).toBeVisible();
  await page
    .getByLabel("Código de verificación")
    .fill(await emailCode(address));
  await page.getByRole("button", { name: "Verificar correo" }).click();
}

/** Fase 22: los resultados automáticos viven en la pestaña «Análisis»; «Dataset» se abre
 * primero. La pestaña aparece cuando la carga termina. */
export async function openAnalysis(page: Page) {
  const tab = page.getByRole("tab", { name: "Análisis", exact: true });
  await expect(tab).toBeVisible({ timeout: 30000 });
  await tab.click();
  await expect(tab).toHaveAttribute("aria-selected", "true");
}
