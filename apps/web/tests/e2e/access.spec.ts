import { expect, test } from "@playwright/test";
import { emailCode, verifyOnScreen } from "./helpers";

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
