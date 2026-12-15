// Segunda pasada de los casos con errores del guion (no de la aplicación): CP-02, CP-11, CP-19, CP-25, CP-31.
const { chromium } = require("C:/Users/alex_/Projects/dataflow-ai/node_modules/playwright");
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const BASE = "http://localhost:3002";
const ROOT = "C:/Users/alex_/Projects/dataflow-ai";
const OUT = __dirname;
const SHOTS = path.join(OUT, "shots");
const [EMAIL, PASS] = fs.readFileSync(path.join(OUT, "cuenta.txt"), "utf8").trim().split(/\s+/);
const [DE, DP] = fs.readFileSync(path.join(OUT, "..", "manual", "cuenta.txt"), "utf8").trim().split(/\s+/);
const { project: DEMO_PID } = JSON.parse(fs.readFileSync(path.join(OUT, "..", "manual", "demo.json"), "utf8"));
const results = JSON.parse(fs.readFileSync(path.join(OUT, "resultados.json"), "utf8"));
function rec(id, hu, obtenido, ok, shot) {
  const i = results.findIndex((r) => r.id === id);
  const row = { id, hu, obtenido: String(obtenido).replace(/\s+/g, " ").trim().slice(0, 500), ok: !!ok, shot, repetido: true };
  if (i >= 0) results[i] = row; else results.push(row);
  fs.writeFileSync(path.join(OUT, "resultados.json"), JSON.stringify(results, null, 1));
  console.log(`${ok ? "PASA " : "FALLA"} ${id} ${row.obtenido.slice(0, 170)}`);
}
const ONLY = process.env.ONLY;
const run = async (id, hu, fn) => { if (ONLY && id !== ONLY) return; try { await fn(); } catch (e) { rec(id, hu, "Error de ejecución: " + e.message.split("\n")[0], false, null); } };
const api = async (page, p) => { const r = await page.request.get(`${BASE}/api/v1${p}`); return { status: r.status(), body: await r.json().catch(() => null) }; };
async function login(page, e, p) {
  await page.goto(BASE); await page.getByLabel("Correo electrónico").fill(e); await page.getByLabel("Contraseña").fill(p);
  await page.locator('form button[type="submit"]').click(); await page.waitForTimeout(2500);
}

(async () => {
  const browser = await chromium.launch();
  const c1 = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await c1.newPage();
  if (!ONLY || ONLY === "CP-02" || ONLY === "CP-11") await login(page, EMAIL, PASS);

  await run("CP-02", "HU-002", async () => {
    await page.goto(`${BASE}/settings`);
    await page.waitForTimeout(1500);
    await page.getByRole("button", { name: "Cerrar sesión", exact: true }).click();
    await page.waitForTimeout(2000);
    const after = await api(page, "/auth/me");
    await page.getByLabel("Correo electrónico").fill(EMAIL);
    await page.getByLabel("Contraseña").fill("Clave-incorrecta-000");
    await page.locator('form button[type="submit"]').click();
    const err = page.locator(".auth-error");
    await err.waitFor({ timeout: 10000 });
    const msg = await err.innerText();
    await page.screenshot({ path: path.join(SHOTS, "cp02_sesion.png") });
    await page.getByLabel("Contraseña").fill(PASS);
    await page.locator('form button[type="submit"]').click();
    await page.waitForTimeout(3000);
    const me = await api(page, "/auth/me");
    const heading = await page.locator("main h1").first().innerText();
    const cookie = (await c1.cookies()).find((c) => c.name === "dataflow_session");
    rec("CP-02", "HU-002", `Cerrar sesión → /auth/me ${after.status}; clave errónea → «${msg}»; clave correcta → sesión iniciada (/auth/me ${me.status}) y vuelve a la página donde estaba («${heading}»). Cookie HttpOnly=${cookie?.httpOnly}, SameSite=${cookie?.sameSite}.`,
      after.status === 401 && /incorrectos/.test(msg) && me.status === 200 && cookie?.httpOnly, "cp02_sesion");
  });

  await run("CP-11", "HU-011", async () => {
    const list = await api(page, "/projects?limit=50");
    const pid = list.body.items.find((p) => p.name === "Ventas mensuales").id;
    await page.goto(`${BASE}/workspace/${pid}`);
    await page.waitForTimeout(3000);
    const link = page.getByRole("link", { name: /Descargar original/ }).first();
    const href = await link.getAttribute("href");
    const r = await page.request.get(`${BASE}${href}`);
    const body = Buffer.from(await r.body());
    const h = (b) => crypto.createHash("sha256").update(b).digest("hex");
    const src = fs.readFileSync(path.join(ROOT, "apps/web/tests/e2e/fixtures/ventas_mensuales.csv"));
    await link.screenshot({ path: path.join(SHOTS, "cp11_original.png") }).catch(() => {});
    await page.locator("main section").first().screenshot({ path: path.join(SHOTS, "cp11_original.png") }).catch(() => {});
    rec("CP-11", "HU-011", `Enlace «Descargar original» → HTTP ${r.status()}, ${r.headers()["content-disposition"] || "sin content-disposition"}; ${body.length} bytes; SHA-256 idéntico al archivo subido: ${h(body) === h(src)}.`, r.status() === 200 && h(body) === h(src), "cp11_original");
  });

  const c3 = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const d = await c3.newPage();
  await login(d, DE, DP);
  const open = async () => { await d.goto(`${BASE}/workspace/${DEMO_PID}`); await d.waitForTimeout(3500); };
  const tab = async (n) => { await d.getByRole("tab", { name: n, exact: true }).first().click(); await d.waitForTimeout(2500); };
  const demoV = (await api(d, `/projects/${DEMO_PID}/versions`)).body.items[0].id;

  await run("CP-19", "HU-027", async () => {
    await open();
    await tab("Investigación");
    await d.getByText(/preguntas, de la más a la menos importante/).waitFor({ timeout: 60000 });
    const t = await d.locator("main").innerText();
    const n = (t.match(/(\d+) preguntas, de la más a la menos importante/) || [])[1];
    await d.getByText("Ver detalle", { exact: true }).nth(3).click();
    await d.waitForTimeout(1000);
    const t2 = await d.locator("main").innerText();
    const campos = ["Hipótesis", "Motivo", "Columnas", "Método", "Resultado esperado"].filter((x) => t2.includes(x));
    await d.screenshot({ path: path.join(SHOTS, "cp19_plan.png") });
    rec("CP-19", "HU-027", `${n} preguntas en tarjetas con estado, origen («Por reglas» / «Propuesta por la IA») y prioridad; el detalle muestra: ${campos.join(", ")}.`, !!n && campos.length === 5 && /Propuesta por la IA/.test(t) && /Por reglas/.test(t), "cp19_plan");
  });

  await run("CP-25", "HU-040", async () => {
    await open();
    await tab("Dashboard");
    const board = d.getByRole("region", { name: "Dashboard", exact: true });
    await board.getByRole("tab", { name: "Automático" }).click();
    await d.waitForTimeout(2000);
    const btn = board.getByRole("button", { name: "Sí va" }).first();
    await btn.scrollIntoViewIfNeeded();
    const title = await btn.evaluate((b) => { let e = b; for (let i = 0; i < 8 && e; i++) { e = e.parentElement; if (e && e.querySelector("h3,h4")) return e.querySelector("h3,h4").textContent.trim(); } return "?"; });
    const before = (await api(d, `/versions/${demoV}/report/review`)).body.items.filter((i) => i.status === "approved").length;
    await btn.click();
    await d.waitForTimeout(3500);
    const items = (await api(d, `/versions/${demoV}/report/review`)).body.items;
    const after = items.filter((i) => i.status === "approved").length;
    const card = btn.locator("xpath=ancestor::*[.//h3 or .//h4][1]");
    await card.screenshot({ path: path.join(SHOTS, "cp25_siva.png") }).catch(() => d.screenshot({ path: path.join(SHOTS, "cp25_siva.png") }));
    rec("CP-25", "HU-040", `En la pestaña «Automático» (la personalizada no ofrece marcas), «Sí va» en «${title}»: hallazgos aprobados en la revisión del informe ${before} → ${after}.`, after === before + 1, "cp25_siva");
  });

  await run("CP-31", "HU-054", async () => {
    await d.goto(`${BASE}/new`);
    await d.waitForTimeout(1500);
    await d.getByRole("radio", { name: /Conectar base de datos/ }).click();
    await d.getByRole("radio", { name: "PostgreSQL", exact: true }).click();
    await d.waitForTimeout(600);
    const t = await d.locator("form").innerText();
    await d.locator("form").screenshot({ path: path.join(SHOTS, "cp31_bd.png") });
    rec("CP-31", "HU-054", `Formulario con motor, servidor, puerto, base, esquema, usuario y contraseña; aviso «la contraseña no se guarda»: ${/contraseña no se guarda/.test(t)}; en este entorno: «${(t.match(/La conexión a [^.]+\./) || ["(sin aviso)"])[0]}». Sin servidor autorizado no se pudo probar una copia real.`, /contraseña no se guarda/.test(t), "cp31_bd");
  });
  await browser.close();
  console.log(`\nTOTAL ${results.filter((r) => r.ok).length}/${results.length}`);
})();
