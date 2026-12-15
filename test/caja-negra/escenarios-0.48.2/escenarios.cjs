// Pruebas de caja negra de DataFlow AI (anexo de la tesis). Ejecuta las condiciones de cada
// escenario sobre la web local, anota la respuesta de la aplicación y guarda capturas.
// Uso: node escenarios.cjs <correo-demo> <clave-demo> <correo-nuevo> <clave-nueva-12>
const { createRequire } = require("node:module");
const path = require("node:path");
const fs = require("node:fs");
const req = createRequire("C:/Users/alex_/Projects/dataflow-ai/apps/web/package.json");
const { chromium } = req("@playwright/test");

const BASE = "http://localhost:3002";
const OUT = __dirname;
const SHOTS = path.join(OUT, "shots");
const IN = path.join(OUT, "entradas");
const DIR = "C:/Users/alex_/Downloads/CSV de prueba - DataFlow AI";
const [demoEmail, demoPass, newEmail, newPass] = process.argv.slice(2);
const only = process.env.ONLY ? process.env.ONLY.split(",") : null;
const results = fs.existsSync(path.join(OUT, "resultados.json"))
  ? JSON.parse(fs.readFileSync(path.join(OUT, "resultados.json"), "utf8"))
  : {};
const record = (scenario, id, condition, observed, shot) => {
  results[scenario] = results[scenario] || [];
  results[scenario] = results[scenario].filter((r) => r.id !== id);
  results[scenario].push({ id, condition, observed, shot });
  fs.writeFileSync(path.join(OUT, "resultados.json"), JSON.stringify(results, null, 2));
  console.log(`[${scenario}.${id}] ${condition} → ${observed.slice(0, 160)}`);
};
const shot = async (page, name, full = false) => {
  await page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: full });
  return `${name}.png`;
};
const text = async (page) => (await page.locator("main").innerText().catch(() => "")).replace(/\s+/g, " ");
const between = (t, a, b) => {
  const i = t.indexOf(a);
  if (i < 0) return t.slice(0, 300);
  const j = b ? t.indexOf(b, i + a.length) : -1;
  return t.slice(i, j > 0 ? j + b.length : i + 400);
};
const alerts = async (page) =>
  (await page.locator('[role="alert"], [role="status"]').allInnerTexts()).filter((s) => s.trim()).join(" | ");
const near = async (page, locator, name) => {
  await locator.scrollIntoViewIfNeeded().catch(() => {});
  await page.waitForTimeout(300);
  return shot(page, name);
};
const validity = (page, label) =>
  page.getByLabel(label, { exact: true }).evaluate((el) => el.validationMessage).catch(() => "");

function inputs() {
  fs.mkdirSync(IN, { recursive: true });
  const w = (n, c) => fs.writeFileSync(path.join(IN, n), c);
  w("notas.txt", "esto no es una tabla\n");
  w("libro_antiguo.xls", Buffer.from("D0CF11E0A1B11AE1", "hex"));
  w("vacio.csv", "");
  w("ventas.csv", "id,region,importe\n1,Norte,10\n2,Sur,20\n3,Norte,30\n");
  const big = path.join(IN, "grande.csv");
  if (!fs.existsSync(big) || fs.statSync(big).size !== 50 * 1024 * 1024 + 1) {
    const fd = fs.openSync(big, "w");
    const line = Buffer.from("1,Norte,10\n");
    fs.writeSync(fd, Buffer.from("id,region,importe\n"));
    let written = 18;
    const chunk = Buffer.alloc(line.length * 100000, line.toString());
    while (written + chunk.length <= 50 * 1024 * 1024 + 1) {
      fs.writeSync(fd, chunk);
      written += chunk.length;
    }
    fs.writeSync(fd, Buffer.alloc(50 * 1024 * 1024 + 1 - written, "9"));
    fs.closeSync(fd);
  }
  w("a.csv", "id_a,valor\n1,10\n2,20\n");
  w("b.csv", "codigo,precio\nX,5\nY,7\n");
  for (let i = 1; i <= 6; i++) w(`t${i}.csv`, `id_${i},v\n1,1\n`);
}

async function login(page, email, password) {
  await page.goto(`${BASE}/login`);
  await page.getByLabel("Correo electrónico").fill(email);
  await page.getByLabel("Contraseña", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
}

async function e1(page) {
  const S = "E1";
  await page.goto(`${BASE}/register`);
  const name = page.getByLabel("Nombre", { exact: true });
  const email = page.getByLabel("Correo electrónico");
  const pass = page.getByLabel("Contraseña", { exact: true });
  const submit = page.getByRole("button", { name: "Crear cuenta", exact: true });
  // 1. Todo vacío
  await submit.click();
  await page.waitForTimeout(600);
  record(S, 1, "Nombre, correo y contraseña vacíos", (await validity(page, "Nombre")) || between(await text(page), "Crea tu cuenta", "Crear cuenta"), await shot(page, "e1-1-vacio"));
  // 2. Nombre de 1 carácter (límite inferior - 1)
  await name.fill("A");
  await email.fill("caja@example.com");
  await pass.fill("Clave-segura-2026");
  await submit.click();
  await page.waitForTimeout(600);
  record(S, 2, "Nombre de 1 carácter (límite 2)", between(await text(page), "Nombre", "Correo electrónico"), await shot(page, "e1-2-nombre-corto"));
  // 3. Correo sin @
  await name.fill("Tester");
  await email.fill("correo-invalido");
  await submit.click();
  await page.waitForTimeout(400);
  record(S, 3, "Correo sin «@»", await validity(page, "Correo electrónico"), await shot(page, "e1-3-correo"));
  // 4. Contraseña de 11 caracteres (límite 12 - 1)
  await email.fill("caja@example.com");
  await pass.fill("Clave-2026A");
  await submit.click();
  await page.waitForTimeout(600);
  record(S, 4, "Contraseña de 11 caracteres (límite 12)", between(await text(page), "Contraseña", "Crear cuenta"), await shot(page, "e1-4-clave-11"));
  // 5. Correo ya registrado
  await email.fill(demoEmail);
  await pass.fill("Clave-segura-2026");
  await submit.click();
  await page.waitForTimeout(2500);
  record(S, 5, "Correo ya registrado", between(await text(page), "Contraseña", "¿Ya tienes"), await shot(page, "e1-5-repetido"));
  // 6. Nombre de 2 caracteres y contraseña de 12 (límites exactos): cuenta creada
  if (process.env.E1_NOCREATE) return;
  await page.goto(`${BASE}/register`);
  await page.getByLabel("Nombre", { exact: true }).fill("Ab");
  await page.getByLabel("Correo electrónico").fill(newEmail);
  await page.getByLabel("Contraseña", { exact: true }).fill(newPass);
  await page.getByRole("button", { name: "Crear cuenta", exact: true }).click();
  await page.getByRole("heading", { name: "Verifica tu correo" }).waitFor({ timeout: 30000 });
  record(S, 6, "Nombre de 2 y contraseña de 12 caracteres (límites aceptados)", between(await text(page), "Verifica tu correo", "minutos."), await shot(page, "e1-6-creada"));
}

async function e2(page) {
  const S = "E2";
  // Cuenta sin verificar (creada en E1): al iniciar sesión debería pedirse el código
  await login(page, newEmail, newPass);
  await page.waitForTimeout(4000);
  const asked = await page.getByRole("heading", { name: "Verifica tu correo" }).count();
  record(S, 0, "Iniciar sesión con la cuenta sin verificar", asked ? "Pide el código de verificación" : `No pide el código: muestra «${between(await text(page), "Hola", "decisión.")}» y «${(/No se pudo cargar[^.]*\./.exec(await text(page)) ?? [""])[0]}»`, await shot(page, process.env.TAG ? `e2-0-login-sin-verificar-${process.env.TAG}` : "e2-0-login-sin-verificar"));
  if (!asked) {
    await page.reload();
    await page.waitForTimeout(3000);
  }
  await page.getByRole("heading", { name: "Verifica tu correo" }).waitFor({ timeout: 20000 });
  const code = page.getByLabel("Código de verificación");
  const verify = page.getByRole("button", { name: "Verificar correo" });
  await code.fill("12345");
  await verify.click();
  await page.waitForTimeout(1500);
  record(S, 1, "Código de 5 dígitos", (await code.evaluate((el) => el.validationMessage)) || between(await text(page), "Código de verificación", "Verificar correo"), await shot(page, "e2-1-codigo-5"));
  for (let i = 0; i < 5; i++) {
    await code.fill("000000");
    await verify.click();
    await page.waitForTimeout(1500);
    const t = between(await text(page), "Código de verificación", "Verificar correo");
    record(S, 2 + i, `Código incorrecto, intento ${i + 1}`, t, i === 0 || i === 4 ? await shot(page, `e2-${2 + i}-intento-${i + 1}`) : null);
  }
  await page.goto(`${BASE}/projects`);
  await page.waitForTimeout(1500);
  record(S, 7, "Abrir /projects sin verificar el correo", between(await text(page), "Verifica tu correo", "minutos."), await shot(page, "e2-7-sin-verificar"));
  await page.getByRole("button", { name: "Usar otra cuenta" }).click();
  await page.waitForTimeout(2000);
  record(S, 8, "«Usar otra cuenta»", `URL: ${new URL(page.url()).pathname}; ` + between(await text(page), "Bienvenido", "Iniciar sesión"), null);
  // Inicio de sesión
  await page.goto(`${BASE}/login`);
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  await page.waitForTimeout(400);
  record(S, 9, "Correo y contraseña vacíos", await validity(page, "Correo electrónico"), await shot(page, "e2-9-vacios"));
  await login(page, "no-existe-caja@example.com", "Cualquier-clave-1");
  await page.waitForTimeout(2000);
  record(S, 10, "Correo sin cuenta", between(await text(page), "¿Olvidaste", "Iniciar sesión"), null);
  await login(page, demoEmail, "Clave-incorrecta-1");
  await page.waitForTimeout(2000);
  record(S, 11, "Contraseña incorrecta", between(await text(page), "¿Olvidaste", "Iniciar sesión"), await shot(page, "e2-11-incorrecta"));
  await login(page, demoEmail, demoPass);
  await page.getByRole("button", { name: "Ver perfil" }).waitFor({ timeout: 20000 });
  record(S, 12, "Correo y contraseña correctos", `URL: ${new URL(page.url()).pathname}; sesión abierta`, await shot(page, "e2-12-dentro"));
  await page.goto(`${BASE}/settings`);
  await page.getByRole("button", { name: "Cerrar sesión", exact: true }).click();
  await page.waitForTimeout(2000);
  record(S, 13, "«Cerrar sesión»", `URL: ${new URL(page.url()).pathname}`, null);
}

async function e3(page) {
  const S = "E3";
  await page.goto(`${BASE}/login`);
  await page.getByRole("button", { name: "¿Olvidaste tu contraseña?" }).click();
  await page.getByLabel("Correo electrónico").fill("no-existe-caja@example.com");
  await page.getByRole("button", { name: "Enviar código" }).click();
  await page.waitForTimeout(3000);
  record(S, 1, "Correo sin cuenta", between(await text(page), "Recupera tu contraseña", "Cambiar contraseña"), await shot(page, "e3-1-neutro"));
  await page.getByLabel("Código de 6 dígitos").fill("123456");
  await page.getByLabel("Contraseña nueva").fill("Corta-2026");
  await page.getByRole("button", { name: "Cambiar contraseña" }).click();
  await page.waitForTimeout(1500);
  record(S, 2, "Contraseña nueva de 10 caracteres", between(await text(page), "Contraseña nueva", "Cambiar contraseña"), await shot(page, "e3-2-corta"));
  await page.getByLabel("Contraseña nueva").fill("Clave-nueva-segura-2026");
  await page.getByRole("button", { name: "Cambiar contraseña" }).click();
  await page.waitForTimeout(2000);
  record(S, 3, "Código incorrecto con contraseña válida", between(await text(page), "Contraseña nueva", "Cambiar contraseña"), await shot(page, "e3-3-codigo"));
}

async function choose(page, file) {
  await page.goto(`${BASE}/new`);
  await page.locator('input[type="file"]').first().setInputFiles(file);
  await page.waitForTimeout(1200);
  return between(await text(page), "Seleccionar archivo", "El original se conserva");
}

async function e4(page) {
  const S = "E4";
  await login(page, demoEmail, demoPass);
  await page.getByRole("button", { name: "Ver perfil" }).waitFor({ timeout: 20000 });
  const cases = [
    [1, "Archivo de texto (.txt)", path.join(IN, "notas.txt"), "e4-1-txt"],
    [2, "Excel antiguo (.xls)", path.join(IN, "libro_antiguo.xls"), "e4-2-xls"],
    [3, "CSV vacío (0 bytes)", path.join(IN, "vacio.csv"), "e4-3-vacio"],
    [4, "CSV de 50 MB + 1 byte (límite 50 MB)", path.join(IN, "grande.csv"), "e4-4-grande"],
    [5, "CSV válido", path.join(DIR, "ventas_tiendas_2025.csv"), "e4-5-csv"],
    [6, "Excel (.xlsx) válido", path.join(DIR, "personal_rotacion.xlsx"), "e4-6-xlsx"],
    [7, "PDF con tablas", path.join(DIR, "inventario_almacenes.pdf"), "e4-7-pdf"],
  ];
  for (const [id, cond, file, name] of cases) {
    const observed = await choose(page, file);
    const field = await page.getByLabel("Nombre del proyecto").inputValue();
    await page.getByRole("button", { name: "Continuar al análisis" }).scrollIntoViewIfNeeded();
    await page.mouse.wheel(0, 120);
    await page.waitForTimeout(300);
    record(S, id, cond, `${observed} · Nombre sugerido: «${field}»`, await shot(page, name));
  }
  await page.getByLabel("Nombre del proyecto").fill("ab");
  await page.getByRole("button", { name: "Continuar al análisis" }).click();
  await page.waitForTimeout(800);
  record(S, 8, "Nombre del proyecto de 2 caracteres (límite 3)", between(await text(page), "Nombre del proyecto", "Descripción"), await shot(page, "e4-8-nombre"));
}

async function e5(page) {
  const S = "E5";
  await login(page, demoEmail, demoPass);
  await page.getByRole("button", { name: "Ver perfil" }).waitFor({ timeout: 20000 });
  const open = async () => {
    await page.goto(`${BASE}/new`);
    await page.getByRole("radio", { name: /Cargar varios archivos relacionados/ }).click();
    return page.getByLabel("Archivos relacionados");
  };
  let input = await open();
  await input.setInputFiles([path.join(IN, "a.csv")]);
  await page.getByLabel("Nombre del proyecto").fill("Caja negra - un archivo");
  await page.getByRole("button", { name: "Ver esquema" }).click().catch(() => {});
  await page.waitForTimeout(1000);
  record(S, 1, "Un solo archivo (mínimo 2)", await alerts(page), await near(page, page.getByRole("button", { name: "Ver esquema" }), "e5-1-uno"));
  input = await open();
  await input.setInputFiles([1, 2, 3, 4, 5, 6].map((i) => path.join(IN, `t${i}.csv`)));
  await page.waitForTimeout(800);
  record(S, 2, "Seis archivos (máximo 5)", await alerts(page), await near(page, page.getByRole("button", { name: "Ver esquema" }), "e5-2-seis"));
  input = await open();
  await input.setInputFiles([path.join(IN, "a.csv"), path.join(DIR, "inventario_almacenes.pdf")]);
  await page.waitForTimeout(800);
  record(S, 3, "Un CSV y un PDF", await alerts(page), await near(page, page.getByRole("button", { name: "Ver esquema" }), "e5-3-pdf"));
  input = await open();
  await input.setInputFiles([path.join(IN, "a.csv"), path.join(IN, "b.csv")]);
  await page.getByLabel("Nombre del proyecto").fill("Caja negra - sin clave común");
  await page.getByRole("button", { name: "Ver esquema" }).click();
  await page.waitForTimeout(4000);
  record(S, 4, "Dos CSV sin una clave común", between(await text(page), "Esquema", "Continuar al análisis"), await shot(page, "e5-4-sin-clave", true));
  input = await open();
  await input.setInputFiles(["clientes.csv", "productos.csv", "pedidos.csv", "detalle_pedidos.csv"].map((f) => path.join(DIR, "relacionados - tienda online", f)));
  await page.getByLabel("Nombre del proyecto").fill("Caja negra - tienda online");
  await page.getByRole("button", { name: "Ver esquema" }).click();
  await page.getByRole("region", { name: "Esquema" }).waitFor({ timeout: 60000 });
  await page.waitForTimeout(1500);
  record(S, 5, "Cuatro CSV relacionados (tienda online)", between(await text(page), "Esquema que se analizará", "Tablas del esquema"), await shot(page, "e5-5-esquema", true));
}

async function tab(page, name) {
  await page.getByRole("tab", { name, exact: true }).first().click();
  await page.waitForTimeout(2500);
}

async function e6(page) {
  const S = "E6";
  await page.goto(`${BASE}/workspace/f03093ea-8a8d-43ed-9629-818d3723693c`);
  await page.waitForTimeout(3000);
  await tab(page, "Registros");
  const search = page.getByPlaceholder("Buscar un valor en todas las columnas");
  for (const [id, value, name] of [[1, "P0450", "e6-1-uno"], [2, "Zapatillas", "e6-2-varios"], [3, "XYZ-no-existe", "e6-3-ninguno"]]) {
    await search.fill(value);
    await search.press("Enter");
    await page.waitForTimeout(2000);
    const t = await text(page);
    const m = /(\d[\d.]*|Ningún) (registros? contienen?|registro)[^.]*\./.exec(t);
    record(S, id, `Buscar «${value}»`, m ? m[0] : between(t, "Buscar", "Filas por página"), await shot(page, name));
  }
  await tab(page, "Diccionario");
  await page.getByRole("button", { name: "Editar la clasificación de region" }).click();
  await page.waitForTimeout(1200);
  record(S, 4, "Editar la clasificación de «region»", "Diálogo con rol, naturaleza, datos personales, formato de fecha y observación; «Guardar corrección» y «Confirmar la automática».", await shot(page, "e6-4-diccionario"));
  await page.keyboard.press("Escape");
}

async function e7(page) {
  const S = "E7";
  await page.goto(`${BASE}/workspace/25bee002-c066-44ff-9690-712d9c699b36`);
  await page.waitForTimeout(3000);
  await tab(page, "Dashboard");
  await page.getByRole("tab", { name: "Automático", exact: true }).click();
  await page.waitForTimeout(1500);
  const form = page.getByRole("form", { name: "Filtros del dashboard" });
  record(S, 1, "Sin filtros", between(await text(page), "Dataset completo", "registros"), await shot(page, "e7-1-sin-filtros"));
  await form.getByLabel("Desde").selectOption("2025-06");
  await form.getByLabel("Hasta").selectOption("2025-01");
  await form.getByRole("button", { name: "Aplicar filtros" }).click();
  await page.waitForTimeout(3000);
  const t2 = await text(page);
  record(S, 2, "«Desde» posterior a «Hasta» (2025-06 a 2025-01)", (await alerts(page)) || (/Subconjunto filtrado[^·]*/.exec(t2)?.[0] ?? ""), await near(page, form, "e7-2-invertido"));
  await form.getByLabel("Desde").selectOption("2025-01");
  await form.getByLabel("Hasta").selectOption({ index: 0 });
  await form.locator("summary", { hasText: "tienda" }).click().catch(() => {});
  await page.getByRole("checkbox", { name: "tienda: Surco" }).check();
  await form.getByRole("button", { name: "Aplicar filtros" }).click();
  await page.waitForTimeout(5000);
  const t3 = await text(page);
  record(S, 3, "Periodo desde 2025-01 y tienda Surco", /Subconjunto filtrado: [^·]*· [^·]*· tienda: Surco/.exec(t3)?.[0] ?? "", await shot(page, "e7-3-filtrado"));
  await page.getByRole("button", { name: "Ver los registros" }).first().click();
  const dialog = page.getByRole("dialog", { name: "Registros de la cifra filtrada" });
  await dialog.waitFor({ timeout: 20000 });
  await page.waitForTimeout(1500);
  record(S, 4, "«Ver los registros» con filtros", between(await dialog.innerText(), "registros cumplen", "Surco."), await shot(page, "e7-4-registros"));
  await page.keyboard.press("Escape");
}

async function e8(page) {
  const S = "E8";
  await page.goto(`${BASE}/workspace/25bee002-c066-44ff-9690-712d9c699b36`);
  await page.waitForTimeout(3000);
  await tab(page, "Informe");
  record(S, 1, "Pestaña Informe", between(await text(page), "Versión", "Descargar PDF"), await shot(page, "e8-1-informe"));
  await page.getByRole("tab", { name: "Revisión de hallazgos" }).click();
  await page.waitForTimeout(2000);
  record(S, 2, "Revisión de hallazgos", between(await text(page), "Sólo los hallazgos", "Generar versión con mi selección"), await shot(page, "e8-2-revision"));
  await page.getByRole("tab", { name: "Historial" }).click();
  await page.waitForTimeout(2000);
  record(S, 3, "Historial de versiones del informe", between(await text(page), "Versión Motivo", "PDF"), await shot(page, "e8-3-historial"));
}

async function e9(page) {
  const S = "E9";
  await page.goto(`${BASE}/projects`);
  await page.waitForTimeout(2500);
  const search = page.getByPlaceholder("Buscar un proyecto…");
  await search.fill("Confusión");
  await page.waitForTimeout(2000);
  record(S, 1, "Buscar «Confusión»", /\d+ de \d+ proyectos/.exec(await text(page))?.[0] ?? "", await shot(page, "e9-1-buscar"));
  await search.fill("no-existe-xyz");
  await page.waitForTimeout(2000);
  record(S, 2, "Buscar un nombre inexistente", between(await text(page), "No encontramos", "estado."), await shot(page, "e9-2-sin-resultados"));
  await search.fill("");
  await page.getByLabel("Filtrar estado").selectOption("archived");
  await page.waitForTimeout(2000);
  record(S, 3, "Filtro «Archivado»", /\d+ de \d+ proyectos/.exec(await text(page))?.[0] ?? "", await shot(page, "e9-3-archivados"));
  await page.goto(`${BASE}/workspace/d7699992-2896-45a9-ac6b-14f03bc5af64`);
  await page.waitForTimeout(2500);
  await page.getByRole("button", { name: "Editar proyecto" }).click();
  await page.getByLabel("Nombre del proyecto").fill("ab");
  await page.getByRole("button", { name: "Guardar cambios" }).click();
  await page.waitForTimeout(1200);
  record(S, 4, "Nombre del proyecto de 2 caracteres al editar", ((await page.getByRole("dialog").innerText().catch(() => "")).replace(/\s+/g, " ")) + " · " + (await validity(page, "Nombre del proyecto")), await shot(page, "e9-4-editar"));
  await page.keyboard.press("Escape");
  await page.goto(`${BASE}/workspace/3f7ead59-af2e-41e7-90c4-848093523380`);
  await page.waitForTimeout(2500);
  const edit = page.getByRole("button", { name: "Editar proyecto" });
  record(S, 5, "Proyecto archivado: «Editar proyecto»", (await edit.isDisabled()) ? "Botón desactivado" : "Botón activo", await shot(page, "e9-5-archivado"));
}

(async () => {
  inputs();
  const browser = await chromium.launch({ args: ["--lang=es-ES"] });
  const context = await browser.newContext({ viewport: { width: 1366, height: 860 }, locale: "es-PE" });
  const page = await context.newPage();
  const run = { e1, e2, e3, e4, e5, e6, e7, e8, e9 };
  for (const [key, fn] of Object.entries(run)) {
    if (only && !only.includes(key)) continue;
    try {
      await fn(page);
    } catch (error) {
      console.log(`FALLO del script en ${key}: ${error.message.split("\n")[0]}`);
      await shot(page, `${key}-error`).catch(() => {});
    }
  }
  await browser.close();
})();
