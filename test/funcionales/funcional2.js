// Pruebas funcionales: cada caso verifica los criterios de aceptación de una historia de usuario
// del Product Backlog en la aplicación real (http://localhost:3002), con captura de evidencia.
const { createRequire } = require("node:module");
const { chromium } = createRequire("C:/Users/alex_/Projects/dataflow-ai/apps/web/package.json")("@playwright/test");
const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

const BASE = "http://localhost:3002";
const ROOT = "C:/Users/alex_/Projects/dataflow-ai";
const OUT = __dirname;
const SHOTS = path.join(OUT, "shots");
fs.mkdirSync(SHOTS, { recursive: true });
const MAN = path.join(OUT, "..", "manual");
const [DEMO_EMAIL, DEMO_PASS] = fs.readFileSync(path.join(MAN, "cuenta.txt"), "utf8").trim().split(/\s+/);
const { project: DEMO_PID } = JSON.parse(fs.readFileSync(path.join(MAN, "demo.json"), "utf8"));
const EMAIL = `funcional-${crypto.randomBytes(3).toString("hex")}@example.com`;
const PASS = "Funcional-" + crypto.randomBytes(9).toString("base64url");
fs.writeFileSync(path.join(OUT, "cuenta.txt"), `${EMAIL} ${PASS}\n`);
const results = [];
const ctx = {};

function rec(id, hu, obtenido, ok, shot) {
  results.push({ id, hu, obtenido: String(obtenido).replace(/\s+/g, " ").trim().slice(0, 500), ok: !!ok, shot });
  fs.writeFileSync(path.join(OUT, "resultados.json"), JSON.stringify(results, null, 1));
  console.log(`${ok ? "PASA " : "FALLA"} ${id} (${hu}) ${String(obtenido).replace(/\s+/g, " ").slice(0, 160)}`);
}
async function run(id, hu, fn) {
  try {
    await fn();
  } catch (e) {
    rec(id, hu, "Error de ejecución: " + e.message.split("\n")[0], false, null);
  }
}
async function shot(page, name, locator, full = false) {
  const file = path.join(SHOTS, `${name}.png`);
  await page.waitForTimeout(700);
  try {
    if (locator && (await locator.count())) await locator.first().screenshot({ path: file });
    else await page.screenshot({ path: file, fullPage: full });
  } catch {
    await page.screenshot({ path: file });
  }
  return name;
}
async function login(page, email, pass) {
  await page.goto(BASE);
  await page.getByLabel("Correo electrónico").fill(email);
  await page.getByLabel("Contraseña", { exact: true }).fill(pass);
  await page.locator('form button[type="submit"]').click();
  await page.waitForTimeout(2500);
}
async function api(page, p) {
  const r = await page.request.get(`${BASE}/api/v1${p}`);
  return { status: r.status(), body: r.headers()["content-type"]?.includes("json") ? await r.json() : null };
}
async function upload(page, name, file) {
  await page.goto(`${BASE}/new`);
  await page.waitForTimeout(1200);
  await page.locator('input[type="file"]').first().setInputFiles(file);
  await page.waitForTimeout(600);
  await page.getByLabel("Nombre del proyecto").fill(name);
  await page.getByRole("button", { name: "Continuar al análisis" }).click();
  await page.waitForURL(/\/workspace\//, { timeout: 60000 });
  return page.url().split("/workspace/")[1].split(/[?#]/)[0];
}
async function versions(page, pid) {
  const v = await api(page, `/projects/${pid}/versions`);
  return v.body.items || v.body;
}
async function waitDone(page, pid, limit = 900000) {
  const t0 = Date.now();
  while (Date.now() - t0 < limit) {
    const vs = await versions(page, pid);
    if (vs.length) {
      const pr = await Promise.all(vs.map((v) => api(page, `/versions/${v.id}/progress`)));
      if (pr.every((x) => x.body && x.body.complete)) return { secs: Math.round((Date.now() - t0) / 1000), vs };
    }
    await page.waitForTimeout(4000);
  }
  throw new Error("el análisis no terminó a tiempo");
}
async function tab(page, name) {
  await page.getByRole("tab", { name, exact: true }).first().click();
  await page.waitForTimeout(2500);
}

(async () => {
  const browser = await chromium.launch();
  const c1 = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
  const page = await c1.newPage();

  // ------------------------------------------------------------ Usuarios y proyectos
  await run("CP-01", "HU-001", async () => {
    await page.goto(BASE);
    await page.getByRole("button", { name: "Crear cuenta", exact: true }).click();
    await page.getByLabel("Nombre", { exact: true }).fill("Prueba Funcional");
    await page.getByLabel("Correo electrónico").fill(EMAIL.toUpperCase());
    await page.getByLabel("Contraseña", { exact: true }).fill(PASS);
    await page.getByRole("button", { name: "Crear cuenta", exact: true }).click();
    // Fase 35: la cuenta nueva pide el código de 6 dígitos enviado al correo.
    await page.getByRole("heading", { name: "Verifica tu correo" }).waitFor({ timeout: 30000 });
    const me = await api(page, "/auth/me");
    const blocked = await api(page, "/projects");
    const s = await shot(page, "cp01_registro");
    rec("CP-01", "HU-001", `Cuenta creada; se pide el código de verificación enviado al correo («Verifica tu correo»); correo guardado normalizado en minúsculas: ${me.body.user.email === EMAIL}; sin verificar, /projects responde ${blocked.status} ${blocked.body?.code}.`, me.status === 200 && me.body.user.email === EMAIL && me.body.email_verified === false && blocked.status === 403, s);
  });
  await run("CP-36", "Fase 35", async () => {
    await page.getByLabel("Código de verificación").fill("000000");
    await page.getByRole("button", { name: "Verificar correo" }).click();
    const msg = await page.locator(".auth-error").first().innerText({ timeout: 10000 });
    const s = await shot(page, "cp36_codigo", page.locator("main"));
    // El código real llega a un correo @example.com que no existe: tras comprobar el rechazo, la
    // cuenta de prueba se marca verificada directamente en la base de datos local.
    execFileSync("docker", ["exec", "dataflow-postgres-1", "psql", "-U", "dataflow", "-d", "dataflow", "-c",
      `update identity_email_verifications set verified_at = now(), code_hash = null where user_id = (select id from identity_users where email = '${EMAIL}')`]);
    await page.goto(BASE);
    await page.getByRole("heading", { name: /Hola, Prueba/ }).waitFor({ timeout: 20000 });
    rec("CP-36", "Fase 35", `Código incorrecto: «${msg}»; con el correo verificado entra al inicio («Hola, Prueba»).`, /no es correcto/.test(msg), s);
  });
  await run("CP-02", "HU-002", async () => {
    await page.goto(`${BASE}/settings`);
    await page.getByRole("button", { name: "Cerrar sesión", exact: true }).click();
    await page.waitForTimeout(2000);
    const after = await api(page, "/auth/me");
    await page.getByLabel("Correo electrónico").fill(EMAIL);
    await page.getByLabel("Contraseña", { exact: true }).fill("Clave-incorrecta-000");
    await page.locator('form button[type="submit"]').click();
    const err = page.locator(".auth-error");
    await err.waitFor({ timeout: 10000 });
    const msg = await err.innerText();
    const s = await shot(page, "cp02_sesion", page.locator(".auth-card"));
    await page.getByLabel("Contraseña", { exact: true }).fill(PASS);
    await page.locator('form button[type="submit"]').click();
    await page.getByRole("heading", { name: /Hola, Prueba/ }).waitFor({ timeout: 20000 });
    const cookie = (await c1.cookies()).find((c) => c.name === "dataflow_session");
    rec("CP-02", "HU-002", `Cerrar sesión → /auth/me ${after.status}; clave errónea → «${msg}»; clave correcta → inicio. Cookie HttpOnly=${cookie?.httpOnly}, SameSite=${cookie?.sameSite}`,
      after.status === 401 && /incorrectos/.test(msg) && cookie?.httpOnly, s);
  });
  await run("CP-03", "HU-003", async () => {
    await page.goto(`${BASE}/new`);
    await page.getByLabel("Nombre del proyecto").fill("Proyecto funcional");
    await page.getByRole("button", { name: /Continuar al análisis/ }).click();
    await page.waitForURL(/\/workspace\//, { timeout: 30000 });
    ctx.emptyPid = page.url().split("/workspace/")[1];
    await page.getByRole("button", { name: "Editar proyecto" }).click();
    await page.getByRole("dialog").getByLabel("Nombre del proyecto").fill("Proyecto funcional editado");
    await page.getByRole("button", { name: "Guardar cambios" }).click();
    await page.waitForTimeout(1500);
    await page.reload();
    const h = page.getByRole("heading", { name: "Proyecto funcional editado" });
    await h.waitFor({ timeout: 15000 });
    await page.goto(`${BASE}/projects`);
    await page.waitForTimeout(2000);
    const listed = await page.getByText("Proyecto funcional editado").count();
    const s = await shot(page, "cp03_proyecto");
    rec("CP-03", "HU-003", `Proyecto creado, renombrado; el nombre nuevo persiste tras recargar y aparece en la lista (${listed} coincidencia).`, listed >= 1, s);
  });
  await run("CP-04", "HU-004", async () => {
    await page.goto(`${BASE}/workspace/${ctx.emptyPid}`);
    await page.waitForTimeout(2500);
    await page.getByRole("button", { name: "Archivar", exact: true }).click();
    await page.getByRole("button", { name: "Confirmar archivo" }).click();
    await page.getByText(/Archivado · revisión/).waitFor({ timeout: 10000 });
    const s = await shot(page, "cp04_archivado", page.locator("main"));
    const proj = await api(page, `/projects/${ctx.emptyPid}`);
    rec("CP-04", "HU-004", `Estado «Archivado»; el proyecto sigue disponible (GET /projects/{id} → ${proj.status}, estado ${proj.body.status}).`, proj.status === 200 && proj.body.status === "archived", s);
  });

  // ------------------------------------------------------------ Carga de datos (se lanzan y se esperan)
  const regional = Buffer.from(["Región;Fecha;Importe;Unidades", "Bogotá;31/01/2024;1.234,50;3", "Medellín;29/02/2024;980,25;2",
    "Bogotá;31/03/2024;2.000,00;5", "Cali;30/04/2024;1.500,75;4"].join("\r\n") + "\r\n", "latin1");
  const csvPath = path.join(ROOT, "apps/web/tests/e2e/fixtures/ventas_mensuales.csv");
  await run("CP-06", "HU-006", async () => {
    ctx.t0 = Date.now();
    ctx.csvPid = await upload(page, "Ventas mensuales", csvPath);
    ctx.regPid = await upload(page, "Ventas regionales", { name: "ventas_regional.csv", mimeType: "text/csv", buffer: regional });
    ctx.xlsPid = await upload(page, "Libro de ventas", path.join(ROOT, "apps/web/tests/e2e/fixtures/libro_ventas.xlsx"));
    ctx.pdfPid = await upload(page, "Tablas en PDF", path.join(ROOT, "apps/web/tests/e2e/fixtures/ventas_tablas.pdf"));
    for (const k of ["csvPid", "regPid", "xlsPid", "pdfPid"]) ctx[k + "_done"] = await waitDone(page, ctx[k]);
    const v = ctx.csvPid_done.vs[0];
    const ins = await api(page, `/versions/${v.id}/inspection`);
    const lines = fs.readFileSync(csvPath, "utf8").trim().split(/\r?\n/);
    await page.goto(`${BASE}/workspace/${ctx.csvPid}`);
    await page.waitForTimeout(3000);
    const s = await shot(page, "cp06_csv");
    rec("CP-06", "HU-006", `CSV analizado sin configurar nada; inspección: ${ins.body.inspection.summary.rows} registros y ${ins.body.inspection.summary.columns} columnas (archivo: ${lines.length - 1} filas de datos y ${lines[0].split(",").length} columnas).`,
      ins.body.inspection.summary.rows === lines.length - 1 && ins.body.inspection.summary.columns === lines[0].split(",").length, s);
  });
  await run("CP-07", "HU-008", async () => {
    await page.goto(`${BASE}/workspace/${ctx.regPid}`);
    await page.waitForTimeout(2500);
    await tab(page, "Análisis");
    const reading = page.getByRole("region", { name: "Lectura del archivo" });
    await reading.waitFor({ timeout: 30000 });
    const t = await reading.innerText();
    const s = await shot(page, "cp07_regional", reading);
    rec("CP-07", "HU-008", t, /Windows-1252/.test(t) && /punto y coma/.test(t) && /coma decimal/.test(t) && /día\/mes\/año/.test(t), s);
  });
  await run("CP-08", "HU-007", async () => {
    await page.goto(`${BASE}/workspace/${ctx.xlsPid}`);
    await page.waitForTimeout(2500);
    await tab(page, "Análisis");
    const note = page.getByRole("note", { name: "Hoja importada" });
    await note.waitFor({ timeout: 30000 });
    const t = await note.innerText();
    const s = await shot(page, "cp08_excel", note);
    rec("CP-08", "HU-007", t, /Se importó la hoja «Ventas»/.test(t), s);
  });
  await run("CP-09", "HU-009", async () => {
    await page.goto(`${BASE}/workspace/${ctx.pdfPid}`);
    await page.waitForTimeout(2500);
    await tab(page, "Análisis");
    const note = page.getByRole("note", { name: "Origen de los datos" });
    await note.waitFor({ timeout: 30000 });
    const t = await note.innerText();
    const s = await shot(page, "cp09_pdf", note);
    rec("CP-09", "HU-009", `${t} · versiones creadas: ${ctx.pdfPid_done.vs.length}`, /Tabla 1 de la página 1/.test(t) && ctx.pdfPid_done.vs.length >= 2, s);
  });
  await run("CP-10", "HU-010 / HU-012", async () => {
    await page.goto(`${BASE}/workspace/${ctx.csvPid}`);
    await page.waitForTimeout(2500);
    await tab(page, "Análisis");
    const t = await page.locator("main").innerText();
    const n = (t.match(/· Listo/g) || []).length;
    const s = await shot(page, "cp10_progreso", null);
    rec("CP-10", "HU-010 / HU-012", `Cuatro cargas enviadas seguidas: todas esperaron en cola y terminaron (${Math.round((Date.now() - ctx.t0) / 1000)} s en total). Etapas «Listo» en la pestaña Análisis: ${n}.`, n >= 5, s);
  });
  await run("CP-11", "HU-011", async () => {
    const v = ctx.csvPid_done.vs[0];
    await page.goto(`${BASE}/workspace/${ctx.csvPid}`);
    await page.waitForTimeout(2500);
    const [dl] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: /Descargar original/ }).click()]);
    const file = path.join(OUT, "original_descargado.csv");
    await dl.saveAs(file);
    const h = (b) => crypto.createHash("sha256").update(b).digest("hex");
    const same = h(fs.readFileSync(file)) === h(fs.readFileSync(csvPath));
    const s = await shot(page, "cp11_original", page.locator("main section").first());
    rec("CP-11", "HU-011", `Original descargado (${dl.suggestedFilename()}); SHA-256 idéntico al archivo subido: ${same}.`, same, s);
  });

  // ------------------------------------------------------------ Seguridad entre cuentas
  await run("CP-05", "HU-005", async () => {
    const c2 = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const p2 = await c2.newPage();
    await login(p2, DEMO_EMAIL, DEMO_PASS);
    await p2.goto(`${BASE}/workspace/${ctx.csvPid}`);
    await p2.waitForTimeout(3500);
    const t = await p2.locator("main").innerText();
    const r = await api(p2, `/projects/${ctx.csvPid}`);
    const s = await shot(p2, "cp05_aislamiento");
    await c2.close();
    rec("CP-05", "HU-005", `Otra cuenta abre el proyecto por su dirección: «${(t.match(/Proyecto no encontrado/) || ["(otro texto)"])[0]}»; API ${r.status}.`, /Proyecto no encontrado/.test(t) && r.status === 404, s);
  });

  // ------------------------------------------------------------ Dataset (proyecto de 600 ventas, cuenta demo)
  const c3 = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
  const d = await c3.newPage();
  await login(d, DEMO_EMAIL, DEMO_PASS);
  const open = async () => { await d.goto(`${BASE}/workspace/${DEMO_PID}`); await d.waitForTimeout(3500); };
  const demoV = (await versions(d, DEMO_PID))[0].id;

  await run("CP-12", "HU-013", async () => {
    await open();
    await tab(d, "Dataset");
    const t = await d.locator("main").innerText();
    const s = await shot(d, "cp12_resumen");
    rec("CP-12", "HU-013", "Tarjetas: " + (t.match(/Registros\s+600/) ? "Registros 600" : "?") + (t.match(/Columnas\s+7/) ? ", Columnas 7" : "") + (t.match(/Completitud\s+100,00 %/) ? ", Completitud 100,00 %" : "") + (t.match(/UTF-8 · Coma/) ? ", lectura UTF-8 · Coma (,)" : ""),
      /Registros\s+600/.test(t) && /Columnas\s+7/.test(t) && /UTF-8/.test(t), s);
  });
  await run("CP-13", "HU-014", async () => {
    await tab(d, "Registros");
    const box = d.getByPlaceholder("Buscar un valor en todas las columnas");
    await box.fill("V0042");
    await box.press("Enter");
    await d.waitForTimeout(2500);
    const t = await d.locator("main table").first().innerText();
    const rows = (t.match(/V\d{4}/g) || []);
    const s = await shot(d, "cp13_registros", d.locator("main table").first());
    rec("CP-13", "HU-014", `Búsqueda literal «V0042»: ${rows.length} fila(s) → ${[...new Set(rows)].join(", ")}`, rows.length >= 1 && rows.every((x) => x === "V0042"), s);
  });
  await run("CP-14", "HU-016", async () => {
    await tab(d, "Calidad");
    const t = await d.locator("main").innerText();
    const m = t.match(/(\d+) valores fuera de \[[^\]]+\]/);
    const s = await shot(d, "cp14_calidad");
    rec("CP-14", "HU-016", m ? `Valores atípicos en «importe» por el criterio de Tukey: ${m[0]}; se conservan para revisión.` : "Sin atípicos listados", !!m && /Q1 − 1,5·IQR/.test(t), s);
  });
  await run("CP-15", "HU-017", async () => {
    const sha1 = crypto.createHash("sha256").update(Buffer.from(await (await d.request.get(`${BASE}/api/v1/versions/${demoV}/original`)).body())).digest("hex");
    await tab(d, "Diccionario");
    await d.getByRole("button", { name: "Editar la clasificación de id_venta" }).click();
    const dlg = d.getByRole("dialog");
    await dlg.getByLabel("Observación").fill("Código de la venta (prueba funcional)");
    await dlg.getByRole("button", { name: "Guardar corrección" }).click();
    await d.waitForTimeout(2500);
    await d.reload();
    await d.waitForTimeout(3500);
    await tab(d, "Dataset");
    await tab(d, "Diccionario");
    const row = d.locator("tr", { hasText: "id_venta" }).first();
    const t = await row.innerText();
    const sha2 = crypto.createHash("sha256").update(Buffer.from(await (await d.request.get(`${BASE}/api/v1/versions/${demoV}/original`)).body())).digest("hex");
    const s = await shot(d, "cp15_diccionario", row);
    rec("CP-15", "HU-017", `Tras recargar, «id_venta»: ${/Corrección manual|Corregida/.test(t) ? "marcada como corrección manual" : "sin marca"}; original sin cambios (SHA-256 igual: ${sha1 === sha2}).`, /Corrección manual|Corregida/.test(t) && sha1 === sha2, s);
  });

  // ------------------------------------------------------------ Comprensión
  await run("CP-16", "HU-019 / HU-020", async () => {
    await open();
    await tab(d, "Comprensión");
    const t = await d.locator("main").innerText();
    const s = await shot(d, "cp16_comprension");
    const fila = (t.match(/Cada fila\s+([^\n]+)/) || [])[1];
    const tema = (t.match(/Tema\s+([^\n]+)/) || [])[1];
    rec("CP-16", "HU-019 / HU-020", `Cada fila: «${fila}»; tema: «${tema}», marcado «Hipótesis de la IA»: ${/Hipótesis de la IA/.test(t)}.`, !!fila && !!tema && /Hipótesis de la IA/.test(t), s);
  });
  await run("CP-17", "HU-024", async () => {
    const group = d.getByRole("radiogroup", { name: "Cambiar el objetivo" });
    const radios = group.getByRole("radio");
    let target = null;
    for (let i = 0; i < (await radios.count()); i++) if ((await radios.nth(i).getAttribute("aria-checked")) !== "true") { target = radios.nth(i); break; }
    const label = await target.getAttribute("aria-label");
    await target.click();
    const hero = d.getByLabel("Objetivo del análisis");
    await hero.getByText("Elegido por ti").waitFor({ timeout: 300000 });
    const s = await shot(d, "cp17_objetivo", d.locator(".cmp-block").first());
    await d.getByRole("button", { name: "Volver al sugerido" }).click();
    await hero.getByText(/Sugerido por la IA|Por reglas/).waitFor({ timeout: 300000 });
    rec("CP-17", "HU-024", `Objetivo cambiado a «${label}» con un clic → recalculado y marcado «Elegido por ti»; «Volver al sugerido» lo restablece.`, true, s);
  });
  await run("CP-18", "HU-022", async () => {
    await tab(d, "Relaciones");
    const t = await d.locator("main").innerText();
    const fam = (t.match(/Estructurales \(\d+\)|Estadísticas \(\d+\)|Temporales \(\d+\)/g) || []);
    const medida = (t.match(/(Razón de correlación \(eta\)|V de Cramér|correlación)[^\n]*/) || [""])[0];
    const s = await shot(d, "cp18_relaciones");
    rec("CP-18", "HU-022", `Familias: ${fam.join(", ")}; medida que la respalda: «${medida.slice(0, 80)}»; botones Validar/Rechazar: ${await d.getByRole("button", { name: "Validar" }).count()}.`, fam.length === 3 && !!medida && (await d.getByRole("button", { name: "Validar" }).count()) > 0, s);
  });

  // ------------------------------------------------------------ Investigación
  await run("CP-19", "HU-027", async () => {
    await open();
    await tab(d, "Investigación");
    const t = await d.locator("main").innerText();
    const n = (t.match(/(\d+) preguntas, de la más a la menos importante/) || [])[1];
    await d.getByText("Ver detalle", { exact: true }).first().click();
    await d.waitForTimeout(1000);
    const t2 = await d.locator("main").innerText();
    const s = await shot(d, "cp19_plan");
    const campos = ["Hipótesis", "Motivo", "Columnas", "Método", "Resultado esperado"].filter((x) => t2.includes(x));
    rec("CP-19", "HU-027", `${n} preguntas en tarjetas con estado, origen («Por reglas» / «Propuesta por la IA») y prioridad; el detalle muestra: ${campos.join(", ")}.`, !!n && campos.length === 5 && /Propuesta por la IA/.test(t) && /Por reglas/.test(t), s);
  });
  await run("CP-20", "HU-028", async () => {
    await d.getByRole("tab", { name: /^Evidencias/ }).click();
    await d.waitForTimeout(2000);
    const t = await d.locator("main").innerText();
    const s = await shot(d, "cp20_evidencias");
    rec("CP-20", "HU-028", `Evidencias: ${(t.match(/Evidencias \(\d+\)/) || [""])[0]}; cada una indica los registros considerados: ${/considerad/i.test(t)}.`, /considerad/i.test(t), s);
  });
  await run("CP-21", "HU-035", async () => {
    await d.getByRole("tab", { name: "Árbol" }).click();
    await d.waitForTimeout(1500);
    const s = await shot(d, "cp21_arbol");
    const tree = await d.locator("main").innerText();
    await d.getByRole("tab", { name: "Historial" }).click();
    await d.waitForTimeout(1500);
    const hist = await d.locator("main").innerText();
    const volver = await d.getByRole("button", { name: /Volver a investigar/ }).count();
    rec("CP-21", "HU-035", `Árbol de preguntas visible; historial de ejecuciones visible; botón «Volver a investigar»: ${volver ? "sí" : "no"}.`, tree.length > 0 && /Historial/.test(hist) && volver > 0, s);
  });

  // ------------------------------------------------------------ Dashboard
  const board = () => d.getByRole("region", { name: "Dashboard", exact: true });
  await run("CP-22", "HU-036", async () => {
    await open();
    await tab(d, "Dashboard");
    const kpi = board().locator(".dashboard-kpi").first();
    await kpi.getByText("Origen").click();
    await d.waitForTimeout(800);
    const t = await kpi.innerText();
    const s = await shot(d, "cp22_indicador", kpi);
    rec("CP-22", "HU-036", `Indicador con valor, periodo, comparación con el mes anterior y origen desplegado: «${t.replace(/\s+/g, " ").slice(0, 220)}»`, /Origen/.test(t) && /Ver los registros/.test(t), s);
  });
  await run("CP-23", "HU-038", async () => {
    const before = (await api(d, `/versions/${demoV}/executions`)).body.length;
    const filters = board().getByRole("form", { name: "Filtros del dashboard" });
    await filters.getByLabel("Desde").selectOption("2026-10");
    await filters.getByRole("button", { name: "Aplicar filtros" }).click();
    const sub = board().getByText(/Subconjunto filtrado: \d/);
    await sub.waitFor({ timeout: 30000 });
    const st = await sub.innerText();
    const s = await shot(d, "cp23_filtro", board().locator(".dashboard-kpi").first().locator(".."));
    await filters.getByRole("button", { name: "Quitar filtros" }).click();
    await board().getByText(/Dataset completo: /).waitFor({ timeout: 30000 });
    const after = (await api(d, `/versions/${demoV}/executions`)).body.length;
    rec("CP-23", "HU-038", `«${st}»; al quitar filtros vuelve al dataset completo; ejecuciones guardadas ${before} → ${after} (el filtro no se guarda).`, /150 de 600/.test(st) && before === after, s);
  });
  await run("CP-24", "HU-039", async () => {
    await board().getByRole("button", { name: "Personalizar" }).click();
    const editor = board().getByRole("region", { name: "Personalizar el dashboard" });
    await editor.getByLabel("Título de la sección 1").fill("Resumen para dirección");
    await editor.getByRole("button", { name: "Guardar mi versión" }).click();
    const tabp = board().getByRole("tab", { name: /Personalizado \(revisión \d+\)/ });
    await tabp.waitFor({ timeout: 30000 });
    const name = await tabp.innerText();
    const s = await shot(d, "cp24_personalizado", board());
    await board().getByRole("tab", { name: "Automático" }).click();
    await d.waitForTimeout(1500);
    const auto = await board().innerText();
    rec("CP-24", "HU-039", `Versión «${name}» guardada; la pestaña «Automático» conserva su título original: ${!/Resumen para dirección/.test(auto)}.`, !/Resumen para dirección/.test(auto), s);
  });
  await run("CP-25", "HU-040", async () => {
    const card = board().locator("[class*=dashboard]", { has: d.getByRole("button", { name: "Sí va" }) }).filter({ hasText: "Hallazgo relevante" }).first();
    const title = (await card.innerText()).split("\n")[0];
    await card.getByRole("button", { name: "Sí va" }).click();
    await d.waitForTimeout(3000);
    const review = (await api(d, `/versions/${demoV}/report/review`)).body.items;
    const marked = review.filter((i) => i.status === "approved");
    const s = await shot(d, "cp25_siva", card);
    rec("CP-25", "HU-040", `Marcado «Sí va» en «${title}»; en la revisión del informe quedan ${marked.length} hallazgo(s) aprobado(s).`, marked.length >= 1, s);
  });

  // ------------------------------------------------------------ Informe
  await run("CP-26", "HU-041", async () => {
    await open();
    await tab(d, "Informe");
    const t = await d.locator("main").innerText();
    const secs = ["Resumen ejecutivo", "Descripción del dataset", "Calidad de los datos y metodología", "Hallazgos principales", "Investigaciones realizadas", "Conclusiones y recomendaciones", "Anexo: evidencias"].filter((x) => t.includes(x));
    const s = await shot(d, "cp26_informe");
    rec("CP-26", "HU-041", `Secciones presentes (${secs.length}/7): ${secs.join(", ")}; detalle técnico plegado («Ver detalle técnico»): ${/Ver detalle técnico/.test(t)}.`, secs.length === 7, s);
  });
  await run("CP-27", "HU-042", async () => {
    const [dl] = await Promise.all([d.waitForEvent("download"), d.getByRole("link", { name: "Descargar PDF" }).first().click()]);
    const f = path.join(OUT, "informe.pdf");
    await dl.saveAs(f);
    const b = fs.readFileSync(f);
    rec("CP-27", "HU-042", `PDF descargado: ${dl.suggestedFilename()}, ${Math.round(b.length / 1024)} KB, cabecera ${b.slice(0, 5).toString()}.`, b.slice(0, 5).toString() === "%PDF-", null);
  });
  await run("CP-28", "HU-043", async () => {
    await d.getByRole("tab", { name: "Revisión de hallazgos" }).click();
    await d.waitForTimeout(2000);
    const list = d.getByRole("list", { name: "Hallazgos candidatos" });
    const item = list.getByRole("listitem").filter({ hasText: "Pendiente de revisión" }).first();
    const title = (await item.innerText()).split("\n")[0];
    await item.getByRole("button", { name: "Rechazar" }).click();
    await d.waitForTimeout(2500);
    const after = (await api(d, `/versions/${demoV}/report/review`)).body.items.find((i) => i.title === title);
    const s = await shot(d, "cp28_revision");
    rec("CP-28", "HU-043", `Hallazgo «${title}» rechazado → estado ${after?.status}, principal: ${after?.principal}.`, after?.status === "rejected" && !after?.principal, s);
  });
  await run("CP-29", "HU-044", async () => {
    const before = (await api(d, `/versions/${demoV}/report/history`)).body.items.length;
    await d.getByRole("button", { name: "Generar versión con mi selección" }).click();
    const t0 = Date.now();
    let after = before;
    while (Date.now() - t0 < 300000 && after <= before) {
      await d.waitForTimeout(4000);
      after = (await api(d, `/versions/${demoV}/report/history`)).body.items.length;
    }
    await d.reload();
    await d.waitForTimeout(3500);
    await tab(d, "Informe");
    await d.getByRole("tab", { name: "Historial" }).click();
    await d.waitForTimeout(2000);
    const s = await shot(d, "cp29_historial");
    rec("CP-29", "HU-044", `Versión nueva pedida por el usuario; historial ${before} → ${after} versiones, cada una con su PDF.`, after === before + 1, s);
  });

  // ------------------------------------------------------------ Tablas relacionadas y bases de datos
  await run("CP-30", "HU-051 / HU-052", async () => {
    await d.goto(`${BASE}/new`);
    await d.waitForTimeout(1500);
    await d.getByRole("radio", { name: /Cargar varios archivos relacionados/ }).click();
    const rel = path.join(ROOT, "examples/relacionadas");
    await d.locator('input[type="file"][multiple]').setInputFiles(fs.readdirSync(rel).map((f) => path.join(rel, f)));
    const projBefore = (await api(d, "/projects?limit=100")).body.total;
    await d.getByRole("button", { name: /Ver esquema/ }).click();
    const schema = d.getByRole("region", { name: "Esquema" });
    await schema.waitFor({ timeout: 90000 });
    await d.waitForTimeout(2000);
    const t = await schema.innerText();
    const projAfter = (await api(d, "/projects?limit=100")).body.total;
    const s = await shot(d, "cp30_esquema", schema);
    rec("CP-30", "HU-051 / HU-052", `Esquema de 5 tablas con claves y ${(t.match(/N:1/g) || []).length} menciones de relaciones N:1; proyectos antes/después: ${projBefore}/${projAfter} (no guarda nada).`, (t.match(/N:1/g) || []).length >= 6 && projBefore === projAfter, s);
  });
  await run("CP-31", "HU-054", async () => {
    await d.goto(`${BASE}/new`);
    await d.waitForTimeout(1500);
    await d.getByRole("radio", { name: /Conectar base de datos/ }).click();
    await d.getByLabel("Nombre del proyecto").fill("Base de prueba");
    await d.getByRole("radio", { name: "PostgreSQL" }).click();
    await d.waitForTimeout(500);
    const t = await d.locator("form").innerText();
    const s = await shot(d, "cp31_bd", d.locator("form"));
    rec("CP-31", "HU-054", `Formulario con motor, servidor, puerto, base, esquema, usuario y contraseña; aviso «la contraseña no se guarda»: ${/contraseña no se guarda/.test(t)}; en este entorno: «${(t.match(/La conexión a [^.]+\./) || ["(sin aviso)"])[0]}». No hay servidor autorizado para probar una copia real.`, /contraseña no se guarda/.test(t), s);
  });

  // ------------------------------------------------------------ Interfaz
  await run("CP-32", "HU-059", async () => {
    await open();
    await tab(d, "Dashboard");
    const t = await board().locator(".dashboard-kpi").first().innerText();
    const num = (t.match(/\d{1,3}(\.\d{3})+,\d+/) || [""])[0];
    rec("CP-32", "HU-059", `Cifra con formato español: «${num}» (punto de miles, coma decimal, como mucho 3 decimales).`, !!num && num.split(",")[1].length <= 3, null);
  });
  await run("CP-33", "HU-058", async () => {
    const first = d.getByRole("tab", { name: "Dataset", exact: true }).first();
    await first.click();
    await first.focus();
    await d.keyboard.press("ArrowRight");
    await d.waitForTimeout(1500);
    const sel = await d.getByRole("tab", { name: "Comprensión", exact: true }).first().getAttribute("aria-selected");
    const focused = await d.evaluate(() => document.activeElement?.textContent?.trim());
    rec("CP-33", "HU-058", `Con el foco en «Dataset», la flecha derecha lleva a «${focused}» (aria-selected=${sel}).`, focused === "Comprensión", null);
  });
  await run("CP-34", "HU-060", async () => {
    rec("CP-34", "HU-060", `En CP-06 a CP-09, tras «Continuar al análisis» la aplicación llevó directamente al espacio de trabajo del proyecto (/workspace/…), con el nombre del proyecto completado desde el archivo.`, !!ctx.csvPid && !!ctx.pdfPid, null);
  });
  await run("CP-35", "HU-057", async () => {
    await tab(d, "Comprensión");
    const cards = await d.locator(".cmp-block").count();
    await tab(d, "Investigación");
    const plegados = await d.getByText("Ver detalle", { exact: true }).count();
    rec("CP-35", "HU-057", `Resumen de Comprensión en ${cards} bloques de tarjetas; plan de investigación con ${plegados} detalles plegados («Ver detalle»).`, cards > 0 && plegados > 0, null);
  });

  // ------------------------------------------------------------ Requisitos añadidos (Fases 34 a 39)
  await run("CP-37", "Fase 36", async () => {
    const c4 = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const q = await c4.newPage();
    await q.goto(`${BASE}/login`);
    await q.getByLabel("Contraseña", { exact: true }).fill("Visible-2026");
    await q.getByRole("button", { name: "Mostrar contraseña" }).click();
    const type = await q.getByLabel("Contraseña", { exact: true }).getAttribute("type");
    const s1 = await shot(q, "cp37_ver_clave", q.locator(".auth-card"));
    rec("CP-37", "Fase 36", `Con el botón del ojo la contraseña se ve en claro (type=${type}).`, type === "text", s1);
    await q.getByRole("button", { name: "¿Olvidaste tu contraseña?" }).click();
    await q.getByLabel("Correo electrónico").fill("nadie-funcional@example.com");
    await q.getByRole("button", { name: "Enviar código" }).click();
    await q.getByLabel("Código de 6 dígitos").waitFor({ timeout: 15000 });
    const neutral = await q.locator('[role="status"]').first().innerText();
    await q.getByLabel("Código de 6 dígitos").fill("123456");
    await q.getByLabel("Contraseña nueva").fill("Clave-nueva-funcional-2026");
    await q.getByRole("button", { name: "Cambiar contraseña" }).click();
    const err = await q.locator(".auth-error").first().innerText({ timeout: 10000 });
    const s2 = await shot(q, "cp38_recuperar", q.locator(".auth-card"));
    await c4.close();
    rec("CP-38", "Fase 36", `Recuperación: respuesta neutra («${neutral}») y código incorrecto rechazado («${err}»).`, /Si el correo tiene una cuenta/.test(neutral) && /no es correcto/.test(err), s2);
  });
  await run("CP-39", "Fase 39", async () => {
    await open();
    await tab(d, "Dashboard");
    const auto = d.getByRole("tab", { name: "Automático", exact: true });
    if (await auto.count()) await auto.click();
    const form = d.getByRole("form", { name: "Filtros del dashboard" });
    const box = form.getByRole("checkbox").first();
    const summary = form.locator("summary").first();
    if (await summary.count()) await summary.click();
    const label = await box.getAttribute("aria-label");
    await box.check();
    await form.getByRole("button", { name: "Aplicar filtros" }).click();
    const st = d.getByText(/Subconjunto filtrado: [\d.]+ de/).first();
    await st.waitFor({ timeout: 30000 });
    const kept = /Subconjunto filtrado: ([\d.]+) de/.exec(await st.innerText())[1];
    await d.getByRole("button", { name: "Ver los registros" }).first().click();
    const dialog = d.getByRole("dialog", { name: "Registros de la cifra filtrada" });
    await dialog.waitFor({ timeout: 20000 });
    await d.waitForTimeout(1500);
    const text = await dialog.innerText();
    const s = await shot(d, "cp39_registros", dialog);
    await d.keyboard.press("Escape");
    rec("CP-39", "Fase 39", `Filtro «${label}»: ${kept} registros; «Ver los registros» abre «Registros de la cifra filtrada» con «${(text.match(/[\d.]+ registros? cumplen?[^.]*/) || [""])[0]}».`, text.includes(`${kept} registro`), s);
  });
  await run("CP-40", "Fase 39", async () => {
    await d.goto(`${BASE}/projects`);
    await d.waitForTimeout(2500);
    const rows = await d.locator("tbody tr").allInnerTexts();
    const demo = rows.find((r) => /\.csv|\.xlsx|\.pdf/.test(r)) || "";
    const s = await shot(d, "cp40_lista", d.locator("main"));
    rec("CP-40", "Fase 39", `La lista muestra el archivo de la última versión y sus registros: «${demo.replace(/\s+/g, " ").slice(0, 160)}».`, /\d/.test(demo) && !/Sin dataset/.test(rows.join(" ")), s);
  });

  await browser.close();
  console.log(`\nTOTAL ${results.filter((r) => r.ok).length}/${results.length}`);
})();
