// Pruebas de humo: comprobación rápida de que el despliegue funciona de punta a punta.
// Si una falla, el despliegue no se da por bueno y no se sigue con pruebas más profundas.
const { createRequire } = require("node:module");
const { chromium } = createRequire("C:/Users/alex_/Projects/dataflow-ai/apps/web/package.json")("@playwright/test");
const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

const BASE = "http://localhost:3002";
const API = "http://localhost:8000";
const ROOT = "C:/Users/alex_/Projects/dataflow-ai";
const OUT = __dirname;
const SHOTS = path.join(OUT, "shots");
fs.mkdirSync(SHOTS, { recursive: true });
const EMAIL = `humo-${crypto.randomBytes(3).toString("hex")}@example.com`;
const PASS = "Humo-" + crypto.randomBytes(9).toString("base64url");
fs.writeFileSync(path.join(OUT, "cuenta.txt"), `${EMAIL} ${PASS}\n`);
const results = [];
const ctx = {};
let stop = false;

function rec(id, obtenido, ok, shot, ms) {
  results.push({ id, obtenido: String(obtenido).replace(/\s+/g, " ").trim().slice(0, 600), ok: !!ok, shot, ms });
  fs.writeFileSync(path.join(OUT, "resultados.json"), JSON.stringify(results, null, 1));
  console.log(`${ok ? "PASA " : "FALLA"} ${id} ${ms} ms ${String(obtenido).replace(/\s+/g, " ").slice(0, 170)}`);
}
async function run(id, fn, critical = true) {
  if (stop) {
    rec(id, "No ejecutada: falló una comprobación crítica anterior.", false, null, 0);
    return;
  }
  const t0 = Date.now();
  try {
    const r = await fn();
    rec(id, r.text, r.ok, r.shot || null, Date.now() - t0);
    if (!r.ok && critical) stop = true;
  } catch (e) {
    rec(id, "Error de ejecución: " + e.message.split("\n")[0], false, null, Date.now() - t0);
    if (critical) stop = true;
  }
}
async function shot(page, name, locator) {
  const file = path.join(SHOTS, `${name}.png`);
  await page.waitForTimeout(700);
  try {
    if (locator && (await locator.count())) await locator.first().screenshot({ path: file });
    else await page.screenshot({ path: file });
  } catch {
    await page.screenshot({ path: file });
  }
  return name;
}
async function api(page, p) {
  const r = await page.request.get(`${BASE}/api/v1${p}`);
  const ct = r.headers()["content-type"] || "";
  return { status: r.status(), body: ct.includes("json") ? await r.json() : null, raw: ct.includes("json") ? null : await r.body(), ct };
}
async function tab(page, name) {
  await page.getByRole("tab", { name, exact: true }).first().click();
  await page.waitForTimeout(2500);
}

(async () => {
  const browser = await chromium.launch();
  const c = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
  const page = await c.newPage();

  await run("PH-01", async () => {
    const out = execFileSync("docker", ["ps", "--filter", "name=dataflow-", "--format", "{{.Names}}|{{.Status}}"], { encoding: "utf8" });
    const rows = out.trim().split("\n").filter(Boolean);
    const need = ["dataflow-postgres-1", "dataflow-api-1", "dataflow-worker-1", "dataflow-web-1"];
    const up = need.filter((n) => rows.some((r) => r.startsWith(n + "|Up")));
    const unhealthy = rows.filter((r) => /unhealthy/.test(r));
    return { text: `Contenedores en marcha: ${rows.map((r) => r.replace("|", " → ")).join("; ")}.`, ok: up.length === 4 && !unhealthy.length };
  });
  await run("PH-02", async () => {
    const live = await fetch(`${API}/health/live`);
    const ready = await fetch(`${API}/health/ready`);
    const rb = await ready.json();
    return { text: `/health/live → ${live.status}; /health/ready → ${ready.status} ${JSON.stringify(rb)} (la API conecta con PostgreSQL).`, ok: live.status === 200 && ready.status === 200 && rb.status === "ready" };
  });
  await run("PH-03", async () => {
    const r = await fetch(`${API}/openapi.json`);
    const j = await r.json();
    const paths = Object.keys(j.paths).length;
    const local = JSON.parse(fs.readFileSync(path.join(ROOT, "contracts/openapi/dataflow.json"), "utf8"));
    return { text: `Versión publicada ${j.info.version} (contrato del repositorio: ${local.info.version}); ${paths} rutas.`, ok: r.status === 200 && j.info.version === local.info.version };
  });
  await run("PH-04", async () => {
    const r = await page.goto(BASE);
    await page.getByLabel("Correo electrónico").waitFor({ timeout: 20000 });
    const s = await shot(page, "ph04_inicio");
    return { text: `La web responde ${r.status()} y muestra el formulario de acceso (correo, contraseña y «Crear cuenta»).`, ok: r.status() === 200, shot: s };
  });
  await run("PH-05", async () => {
    const r = await page.request.get(`${BASE}/api/v1/projects`);
    const b = await r.json();
    return { text: `Sin sesión, /api/v1/projects (a través de la web) → ${r.status()} ${b.code}.`, ok: r.status() === 401 };
  });
  await run("PH-06", async () => {
    await page.getByRole("button", { name: "Crear cuenta", exact: true }).click();
    await page.getByLabel("Nombre", { exact: true }).fill("Prueba de humo");
    await page.getByLabel("Correo electrónico").fill(EMAIL);
    await page.getByLabel("Contraseña", { exact: true }).fill(PASS);
    await page.getByRole("button", { name: "Crear cuenta", exact: true }).click();
    await page.getByRole("heading", { name: "Verifica tu correo" }).waitFor({ timeout: 30000 });
    const me = await api(page, "/auth/me");
    const s = await shot(page, "ph06_registro");
    return { text: `Cuenta creada; la aplicación pide el código de verificación («Verifica tu correo»); /auth/me → ${me.status}, correo verificado: ${me.body?.email_verified}.`, ok: me.status === 200 && me.body.email_verified === false, shot: s };
  });
  await run("PH-07", async () => {
    // El código llega por correo; en el entorno local se marca la verificación en la base de datos.
    execFileSync("docker", ["exec", "dataflow-postgres-1", "psql", "-U", "dataflow", "-d", "dataflow", "-c",
      `update identity_email_verifications set verified_at = now(), code_hash = null where user_id = (select id from identity_users where email = '${EMAIL}')`]);
    await c.clearCookies();
    await page.goto(BASE);
    await page.getByLabel("Correo electrónico").fill(EMAIL);
    await page.getByLabel("Contraseña", { exact: true }).fill(PASS);
    await page.locator('form button[type="submit"]').click();
    await page.waitForTimeout(3000);
    const me = await api(page, "/auth/me");
    const pr = await api(page, "/projects");
    const s = await shot(page, "ph07_inicio_sesion");
    return { text: `Inicio de sesión correcto: /auth/me → ${me.status} (verificado: ${me.body?.email_verified}); /projects → ${pr.status} con ${(pr.body?.items || pr.body || []).length} proyectos.`, ok: me.status === 200 && me.body.email_verified === true && pr.status === 200, shot: s };
  });
  await run("PH-08", async () => {
    await page.goto(`${BASE}/new`);
    await page.waitForTimeout(1200);
    await page.locator('input[type="file"]').first().setInputFiles(path.join(ROOT, "apps/web/tests/e2e/fixtures/ventas_mensuales.csv"));
    await page.waitForTimeout(600);
    await page.getByLabel("Nombre del proyecto").fill("Humo · ventas mensuales");
    await page.getByRole("button", { name: "Continuar al análisis" }).click();
    await page.waitForURL(/\/workspace\//, { timeout: 60000 });
    ctx.pid = page.url().split("/workspace/")[1].split(/[?#]/)[0];
    const v = await api(page, `/projects/${ctx.pid}/versions`);
    ctx.vid = (v.body.items || v.body)[0].id;
    const s = await shot(page, "ph08_carga");
    return { text: `CSV subido (ventas_mensuales.csv); proyecto creado y la aplicación abre su espacio de trabajo (/workspace/…); versión ${ctx.vid.slice(0, 8)}… registrada.`, ok: !!ctx.vid, shot: s };
  });
  await run("PH-09", async () => {
    const t0 = Date.now();
    let p;
    while (Date.now() - t0 < 600000) {
      p = (await api(page, `/versions/${ctx.vid}/progress`)).body;
      if (p.complete || p.stages.some((x) => x.state === "failed")) break;
      await page.waitForTimeout(3000);
    }
    ctx.analysis_s = Math.round((Date.now() - t0) / 1000);
    const st = p.stages.map((x) => `${x.title}: ${x.state}`).join("; ");
    return { text: `Análisis automático en ${ctx.analysis_s} s → ${st}.`, ok: p.complete && p.stages.every((x) => x.state === "done" || x.state === "skipped") };
  });
  const open = async () => {
    await page.goto(`${BASE}/workspace/${ctx.pid}`);
    await page.waitForTimeout(3000);
  };
  await run("PH-10", async () => {
    await open();
    await tab(page, "Dataset");
    const t = await page.locator("main").innerText();
    const s = await shot(page, "ph10_dataset");
    const m = t.match(/Registros\s+([\d.]+)/);
    return { text: `Pestaña Dataset con su resumen: registros ${m ? m[1] : "?"}, columnas ${(t.match(/Columnas\s+(\d+)/) || [])[1] || "?"}.`, ok: !!m, shot: s };
  }, false);
  await run("PH-11", async () => {
    await tab(page, "Comprensión");
    const r = await api(page, `/versions/${ctx.vid}/comprehension`);
    const s = await shot(page, "ph11_comprension");
    const cm = r.body?.comprehension || r.body || {};
    return { text: `Pestaña Comprensión → ${r.status}; tema: «${cm.theme || cm.summary?.theme || "—"}»; objetivo del análisis: «${cm.target?.label || "—"}», propuesto por ${cm.target?.origin === "ai" ? "la IA (proveedor real activo)" : cm.target?.origin}.`, ok: r.status === 200 && !!cm.theme, shot: s };
  }, false);
  await run("PH-12", async () => {
    await tab(page, "Investigación");
    const r = await api(page, `/versions/${ctx.vid}/exploration`);
    const s = await shot(page, "ph12_investigacion");
    const n = JSON.stringify(r.body).match(/"results":\[/g);
    return { text: `Pestaña Investigación → ${r.status}; la investigación terminada se muestra con su plan y resultados.`, ok: r.status === 200 && !!n, shot: s };
  }, false);
  await run("PH-13", async () => {
    await tab(page, "Dashboard");
    const auto = page.getByRole("tab", { name: "Automático", exact: true });
    if (await auto.count()) await auto.click();
    await page.waitForTimeout(1500);
    const board = page.getByRole("region", { name: "Dashboard", exact: true });
    const kpis = await board.locator(".dashboard-kpi").count();
    const s = await shot(page, "ph13_dashboard");
    return { text: `Pestaña Dashboard con ${kpis} indicadores y sus gráficos.`, ok: kpis > 0, shot: s };
  }, false);
  await run("PH-14", async () => {
    await tab(page, "Informe");
    const r = await api(page, `/versions/${ctx.vid}/report`);
    const [dl] = await Promise.all([page.waitForEvent("download", { timeout: 60000 }), page.getByRole("link", { name: "Descargar PDF" }).first().click()]);
    const f = path.join(OUT, "informe.pdf");
    await dl.saveAs(f);
    const b = fs.readFileSync(f);
    const s = await shot(page, "ph14_informe");
    return { text: `Pestaña Informe → ${r.status}; PDF descargado (${dl.suggestedFilename()}, ${Math.round(b.length / 1024)} KB, cabecera ${b.slice(0, 5).toString()}).`, ok: r.status === 200 && b.slice(0, 5).toString() === "%PDF-", shot: s };
  }, false);
  await run("PH-15", async () => {
    const r = await api(page, `/versions/${ctx.vid}/export.csv`);
    const head = r.raw ? r.raw.toString("utf8").split("\n")[0] : "";
    return { text: `Exportación CSV estándar → ${r.status} (${r.ct.split(";")[0]}); cabecera: «${head.slice(0, 90)}».`, ok: r.status === 200 && head.length > 0 };
  }, false);
  await run("PH-16", async () => {
    await page.goto(`${BASE}/settings`);
    await page.getByRole("button", { name: "Cerrar sesión", exact: true }).first().click();
    await page.waitForTimeout(2000);
    const me = await api(page, "/auth/me");
    const s = await shot(page, "ph16_salida");
    return { text: `Sesión cerrada: vuelve la pantalla de acceso y /auth/me → ${me.status}.`, ok: me.status === 401, shot: s };
  }, false);

  await browser.close();
  fs.writeFileSync(path.join(OUT, "contexto.json"), JSON.stringify({ ...ctx, email_domain: "example.com" }, null, 1));
  const ok = results.filter((r) => r.ok).length;
  console.log(`\n${ok} de ${results.length} pasan`);
})();
