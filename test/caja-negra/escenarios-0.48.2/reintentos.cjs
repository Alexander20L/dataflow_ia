const { createRequire } = require("node:module");
const path = require("node:path");
const req = createRequire("C:/Users/alex_/Projects/dataflow-ai/apps/web/package.json");
const { chromium } = req("@playwright/test");
const [email, password] = process.argv.slice(2);
(async () => {
  const browser = await chromium.launch({ args: ["--lang=es-ES"] });
  const page = await (await browser.newContext({ viewport: { width: 1366, height: 860 } })).newPage();
  await page.goto("http://localhost:3002/login");
  await page.getByLabel("Correo electrónico").fill(email);
  await page.getByLabel("Contraseña", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  await page.getByRole("heading", { name: "Verifica tu correo" }).waitFor({ timeout: 20000 });
  await page.getByRole("button", { name: "Enviar otro código" }).click();
  await page.waitForTimeout(3000);
  console.log("reenvío:", (await page.locator('[role="alert"], [role="status"]').allInnerTexts()).join(" | "));
  const code = page.getByLabel("Código de verificación");
  for (let i = 1; i <= 5; i++) {
    await code.fill("000000");
    await page.getByRole("button", { name: "Verificar correo" }).click();
    await page.waitForTimeout(1500);
    const msg = (await page.locator('[role="alert"]').allInnerTexts()).join(" | ");
    console.log(`intento ${i}:`, msg);
    if (i === 1 || i === 4 || i === 5) await page.screenshot({ path: path.join(__dirname, "shots", `e2-intento-${i}.png`) });
  }
  await browser.close();
})();
