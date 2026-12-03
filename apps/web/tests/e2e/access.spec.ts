import { expect, test } from "@playwright/test";
import { emailCode, verifyOnScreen, verifyRegistration } from "./helpers";

// Entrar desde /login o /register lleva al inicio, no a «Página no encontrada».
test("registro desde /register e inicio de sesión desde /login terminan en el inicio", async ({
  page,
}) => {
  const email = `acceso-${crypto.randomUUID()}@example.com`;
  const password = "Una-contraseña-de-prueba-123";

  await page.goto("/register");
  await expect(
    page.getByRole("heading", { name: "Crea tu cuenta" }),
  ).toBeVisible();
  await page.getByLabel("Nombre", { exact: true }).fill("Lucía");
  await page.getByLabel("Correo electrónico").fill(email);
  await page.getByLabel("Contraseña", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Crear cuenta", exact: true }).click();
  await verifyOnScreen(page, email);
  await expect(
    page.getByRole("heading", { name: "Hola, Lucía" }),
  ).toBeVisible();
  await expect(page).toHaveURL(/\/$/);

  await page.context().clearCookies();
  await page.goto("/login");
  await expect(
    page.getByRole("heading", { name: "Bienvenido de nuevo" }),
  ).toBeVisible();
  await page.getByLabel("Correo electrónico").fill(email);
  await page.getByLabel("Contraseña", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  await expect(
    page.getByRole("heading", { name: "Hola, Lucía" }),
  ).toBeVisible();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByText("Página no encontrada")).toHaveCount(0);

  // Con la sesión abierta, abrir /login también vuelve al inicio.
  await page.goto("/login");
  await expect(page).toHaveURL(/\/$/);
  await expect(
    page.getByRole("heading", { name: "Hola, Lucía" }),
  ).toBeVisible();
});

// Fase 35 (ADR-054): una cuenta nueva no entra hasta escribir el código de su correo.
test("una cuenta nueva verifica su correo antes de usar la aplicación", async ({
  page,
}) => {
  const email = `verificar-${crypto.randomUUID()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Nombre", { exact: true }).fill("Mateo");
  await page.getByLabel("Correo electrónico").fill(email);
  await page
    .getByLabel("Contraseña", { exact: true })
    .fill("Una-contraseña-de-prueba-123");
  await page.getByRole("button", { name: "Crear cuenta", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Verifica tu correo" }),
  ).toBeVisible();
  await expect(page.getByText(email)).toBeVisible();
  // Sin verificar, la API no deja usar nada.
  const blocked = await page.request.get("/api/v1/projects");
  expect(blocked.status()).toBe(403);
  expect((await blocked.json()).code).toBe("EMAIL_NOT_VERIFIED");

  const first = await emailCode(email);
  const wrong = String((Number(first) + 1) % 1_000_000).padStart(6, "0");
  await page.getByLabel("Código de verificación").fill(wrong);
  await page.getByRole("button", { name: "Verificar correo" }).click();
  await expect(
    page.getByText("El código no es correcto. Te quedan 4 intentos."),
  ).toBeVisible();

  // Otro código: el anterior deja de valer.
  await page.waitForTimeout(1100);
  await page.getByRole("button", { name: "Enviar otro código" }).click();
  await expect(page.getByRole("status")).toContainText(
    "Te enviamos un código nuevo.",
  );
  await verifyOnScreen(page, email);
  await expect(
    page.getByRole("heading", { name: "Hola, Mateo" }),
  ).toBeVisible();
  expect((await page.request.get("/api/v1/projects")).status()).toBe(200);
});

// Fase 36 (ADR-055): ver la contraseña al escribirla y recuperarla con un código por correo.
test("la contraseña se puede mostrar y recuperar con un código por correo", async ({
  page,
}) => {
  const email = `recuperar-${crypto.randomUUID()}@example.com`;
  const registration = await page.request.post("/api/v1/auth/register", {
    headers: { Origin: "http://127.0.0.1:3100" },
    data: { name: "Irene", email, password: "Contrasena-antigua-123" },
  });
  expect(registration.status()).toBe(201);
  await verifyRegistration(page, registration);
  await page.context().clearCookies();

  await page.goto("/login");
  const password = page.getByLabel("Contraseña", { exact: true });
  await password.fill("Se-ve-mientras-escribo");
  await expect(password).toHaveAttribute("type", "password");
  await page.getByRole("button", { name: "Mostrar contraseña" }).click();
  await expect(password).toHaveAttribute("type", "text");
  await page.getByRole("button", { name: "Ocultar contraseña" }).click();
  await expect(password).toHaveAttribute("type", "password");

  await page.getByRole("button", { name: "¿Olvidaste tu contraseña?" }).click();
  await expect(
    page.getByRole("heading", { name: "Recupera tu contraseña" }),
  ).toBeVisible();
  await page.getByLabel("Correo electrónico").fill(email);
  await page.getByRole("button", { name: "Enviar código" }).click();
  await expect(
    page.getByText("Si el correo tiene una cuenta, te enviamos un código."),
  ).toBeVisible();
  await page
    .getByLabel("Código de 6 dígitos")
    .fill(await emailCode(email, "cambiar la contraseña"));
  await page
    .getByLabel("Contraseña nueva", { exact: true })
    .fill("Contrasena-nueva-456789");
  await page.getByRole("button", { name: "Cambiar contraseña" }).click();
  await expect(
    page.getByRole("heading", { name: "Hola, Irene" }),
  ).toBeVisible();

  // Con la contraseña anterior ya no entra; con la nueva, sí.
  await page.context().clearCookies();
  const old = await page.request.post("/api/v1/auth/login", {
    headers: { Origin: "http://127.0.0.1:3100" },
    data: { email, password: "Contrasena-antigua-123" },
  });
  expect(old.status()).toBe(401);
  const fresh = await page.request.post("/api/v1/auth/login", {
    headers: { Origin: "http://127.0.0.1:3100" },
    data: { email, password: "Contrasena-nueva-456789" },
  });
  expect(fresh.status()).toBe(200);
});
