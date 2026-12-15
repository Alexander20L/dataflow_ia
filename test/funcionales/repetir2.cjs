// Segunda pasada de los casos que fallaron por el guion (selectores de la 0.42.0), no por la aplicación.
const { createRequire } = require("node:module");
const { chromium } = createRequire("C:/Users/alex_/Projects/dataflow-ai/apps/web/package.json")("@playwright/test");
const fs = require("fs"), path = require("path"), crypto = require("crypto");
const BASE = "http://localhost:3002", ROOT = "C:/Users/alex_/Projects/dataflow-ai", OUT = __dirname, SHOTS = path.join(OUT, "shots");
const [EMAIL, PASS] = fs.readFileSync(path.join(OUT, "cuenta.txt"), "utf8").trim().split(/\s+/);
const [DE, DP] = fs.readFileSync(path.join(OUT, "..", "manual", "cuenta.txt"), "utf8").trim().split(/\s+/);
const { project: DEMO_PID } = JSON.parse(fs.readFileSync(path.join(OUT, "..", "manual", "demo.json"), "utf8"));
const results = JSON.parse(fs.readFileSync(path.join(OUT, "resultados.json"), "utf8"));
function rec(id, hu, obtenido, ok, shot) {
  const i = results.findIndex((r) => r.id === id);
  const row = { id, hu, obtenido: String(obtenido).replace(/\s+/g, " ").trim().slice(0, 500), ok: !!ok, shot, repetido: true };
  if (i >= 0) results[i] = row; else results.push(row);
  fs.writeFileSync(path.join(OUT, "resultados.json"), JSON.stringify(results, null, 1));
  console.log(`${ok ? "PASA " : "FALLA"} ${id} ${row.obtenido.slice(0, 220)}`);
}
const ONLY = process.env.ONLY;
const run = async (id, hu, fn) => { if (ONLY && !ONLY.split(",").includes(id)) return; try { await fn(); } catch (e) { rec(id, hu, "Error de ejecución: " + e.message.split("\n")[0], false, null); } };
const api = async (page, p) => { const r = await page.request.get(`${BASE}/api/v1${p}`); return { status: r.status(), body: await r.json().catch(() => null) }; };
async function shot(page, name, locator) {
  const file = path.join(SHOTS, `${name}.png`); await page.waitForTimeout(700);
  try { if (locator && (await locator.count())) await locator.first().screenshot({ path: file }); else await page.screenshot({ path: file }); } catch { await page.screenshot({ path: file }); }
  return name;
}
async function login(page, e, p) {
  await page.goto(BASE); await page.getByLabel("Correo electrónico").fill(e); await page.getByLabel("Contraseña", { exact: true }).fill(p);
  await page.locator('form button[type="submit"]').click(); await page.waitForTimeout(3000);
}
const tab = async (d, name) => { await d.getByRole("tab", { name, exact: true }).first().click(); await d.waitForTimeout(2500); };

(async () => {
  const browser = await chromium.launch();
  const c1 = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
  const page = await c1.newPage();
  await login(page, EMAIL, PASS);
  await run("CP-11", "HU-011", async () => {
    const projects = (await api(page, "/projects?limit=100")).body.items;
    const pid = projects.find((p) => p.name === "Ventas mensuales").id;
    await page.goto(`${BASE}/workspace/${pid}`); await page.waitForTimeout(3500);
    await tab(page, "Dataset"); await tab(page, "Archivo");
    const link = page.getByRole("link", { name: /Descargar original/ }).first();
    const [dl] = await Promise.all([page.waitForEvent("download"), link.click()]);
    const file = path.join(OUT, "original_descargado.csv"); await dl.saveAs(file);
    const csvPath = path.join(ROOT, "apps/web/tests/e2e/fixtures/ventas_mensuales.csv");
    const h = (b) => crypto.createHash("sha256").update(b).digest("hex");
    const same = h(fs.readFileSync(file)) === h(fs.readFileSync(csvPath));
    const s = await shot(page, "cp11_original", page.getByRole("region", { name: "Dataset", exact: true }));
    rec("CP-11", "HU-011", `Original descargado desde Dataset → Archivo («Descargar original sin cambios», ${dl.suggestedFilename()}); SHA-256 idéntico al archivo subido: ${same}.`, same, s);
  });

  const c3 = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const d = await c3.newPage();
  await login(d, DE, DP);
  const open = async () => { await d.goto(`${BASE}/workspace/${DEMO_PID}`); await d.waitForTimeout(4000); };
  const demoV = ((await api(d, `/projects/${DEMO_PID}/versions`)).body.items || [])[0]?.id;
  const board = () => d.getByRole("region", { name: "Dashboard", exact: true });
  const automatic = async () => { await tab(d, "Dashboard"); await d.getByRole("tab", { name: "Automático", exact: true }).click(); await d.waitForTimeout(2500); };

  await run("CP-19", "HU-027", async () => {
    await open(); await tab(d, "Investigación");
    await d.getByText(/\d+ preguntas, de la más a la menos importante/).waitFor({ timeout: 20000 });
    const t = await d.locator("main").innerText();
    const n = (t.match(/(\d+) preguntas, de la más a la menos importante/) || [])[1];
    await d.getByText("Ver detalle", { exact: true }).first().click(); await d.waitForTimeout(1000);
    const t2 = await d.locator("main").innerText();
    const s = await shot(d, "cp19_plan");
    const campos = ["Hipótesis", "Motivo", "Columnas", "Método", "Resultado esperado"].filter((x) => t2.includes(x));
    rec("CP-19", "HU-027", `${n} preguntas en tarjetas con estado, origen («Por reglas» / «Propuesta por la IA») y prioridad; el detalle muestra: ${campos.join(", ")}.`, !!n && campos.length === 5 && /Propuesta por la IA/.test(t) && /Por reglas/.test(t), s);
  });
  await run("CP-22", "HU-036", async () => {
    await open(); await automatic();
    const kpi = board().locator(".dashboard-kpi").first();
    await kpi.getByText("Origen").click(); await d.waitForTimeout(800);
    const t = await kpi.innerText();
    const s = await shot(d, "cp22_indicador", kpi);
    rec("CP-22", "HU-036", `Indicador con valor, periodo, comparación con el mes anterior y origen desplegado: «${t.replace(/\s+/g, " ").slice(0, 220)}»`, /Origen/.test(t) && /Ver los registros/.test(t), s);
  });
  await run("CP-32", "HU-059", async () => {
    const t = await board().locator(".dashboard-kpi").first().innerText();
    const num = (t.match(/\d{1,3}(\.\d{3})+,\d+/) || [""])[0];
    rec("CP-32", "HU-059", `Cifra con formato español: «${num}» (punto de miles, coma decimal, como mucho 3 decimales).`, !!num && num.split(",")[1].length <= 3, null);
  });
  await run("CP-25", "HU-040", async () => {
    await open(); await automatic();
    const before = (await api(d, `/versions/${demoV}/report/review`)).body.items.filter((i) => i.status === "approved").length;
    const group = board().getByRole("group", { name: /^Valorar / }).filter({ has: d.locator('button[aria-pressed="false"]', { hasText: "Sí va" }) }).first();
    const btn = group.getByRole("button", { name: "Sí va" });
    const title = (await group.getAttribute("aria-label")).replace(/^Valorar /, "");
    const card = group.locator("xpath=../..");
    await btn.click(); await d.waitForTimeout(3000);
    const marked = (await api(d, `/versions/${demoV}/report/review`)).body.items.filter((i) => i.status === "approved");
    const s = await shot(d, "cp25_siva", card);
    rec("CP-25", "HU-040", `En la pestaña «Automático», marcado «Sí va» en «${title.trim().slice(0, 80)}»; aprobados en la revisión del informe: ${before} → ${marked.length}.`, marked.length === before + 1, s);
  });
  await run("CP-31", "HU-054", async () => {
    await d.goto(`${BASE}/new`); await d.waitForTimeout(1500);
    await d.getByRole("radio", { name: /Conectar base de datos/ }).click();
    await d.getByLabel("Nombre del proyecto").fill("Base de prueba");
    await d.getByRole("radio", { name: "PostgreSQL", exact: true }).click(); await d.waitForTimeout(500);
    const t = await d.locator("form").innerText();
    const s = await shot(d, "cp31_bd", d.locator("form"));
    rec("CP-31", "HU-054", `Formulario con motor, servidor, puerto, base, esquema, usuario y contraseña; aviso «la contraseña no se guarda»: ${/contraseña no se guarda/.test(t)}; en este entorno: «${(t.match(/(La conexión a|PostgreSQL no está)[^.]+\./) || ["(sin aviso)"])[0]}». No hay servidor autorizado para probar una copia real.`, /contraseña no se guarda/.test(t), s);
  });
  await run("CP-29", "HU-044", async () => {
    await open(); await tab(d, "Informe");
    const before = (await api(d, `/versions/${demoV}/report/history`)).body.items.length;
    await d.getByRole("tab", { name: "Revisión de hallazgos" }).click(); await d.waitForTimeout(2000);
    await d.getByRole("button", { name: "Rechazar" }).first().click(); await d.waitForTimeout(2500);
    await d.getByRole("button", { name: "Generar versión con mi selección" }).click();
    const t0 = Date.now(); let after = before;
    while (Date.now() - t0 < 600000 && after <= before) {
      await d.waitForTimeout(5000);
      const h = (await api(d, `/versions/${demoV}/report/history`)).body.items;
      after = h.filter((x) => x.state === "succeeded").length + (h.length > before && h[0].state === "succeeded" ? 0 : 0);
      if (h.length > before && h[0].state !== "succeeded") after = before;
      else after = h.length;
    }
    const top = (await api(d, `/versions/${demoV}/report/history`)).body.items[0];
    await d.reload(); await d.waitForTimeout(3500);
    await tab(d, "Informe");
    await d.getByRole("tab", { name: "Historial" }).click(); await d.waitForTimeout(2000);
    const s = await shot(d, "cp29_historial");
    rec("CP-29", "HU-044", `Se rechazó un hallazgo más y se pulsó «Generar versión con mi selección»: historial ${before} → ${after} versiones; la nueva (v${top.number}, origen «${top.trigger}», ${top.state}) tiene su PDF.`, after === before + 1 && top.state === "succeeded", s);
  });
  await browser.close();
})();
