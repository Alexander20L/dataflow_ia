"use client";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { api, errorMessage, requireData } from "@/lib/api";
import { useAuth } from "./auth-provider";
import { PasswordField } from "./password-field";

/** Fase 36 (ADR-055): cambiar una contraseña olvidada con el código que llega al correo. Al
 * terminar se entra con la contraseña nueva y se cierran las demás sesiones de la cuenta. */
export function PasswordResetForm({ onBack }: { onBack: () => void }) {
  const { acceptSession } = useAuth();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function request(event?: FormEvent) {
    event?.preventDefault();
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) {
      setError("Escribe un correo válido.");
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api.POST("/api/v1/auth/password-reset", {
        body: { email: email.trim() },
      });
      if (!result.response.ok) requireData(result);
      setSent(true);
      setCode("");
      setNotice(
        "Si el correo tiene una cuenta, te enviamos un código. Revisa también la carpeta de spam.",
      );
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function confirm(event: FormEvent) {
    event.preventDefault();
    if (!/^\d{6}$/.test(code)) {
      setError("Escribe los 6 dígitos del código.");
      return;
    }
    if (password.length < 12) {
      setError("La contraseña nueva debe tener al menos 12 caracteres.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const result = await api.POST("/api/v1/auth/password-reset/confirm", {
        body: { email: email.trim(), code, password },
      });
      await acceptSession(requireData(result));
    } catch (failure) {
      setError(errorMessage(failure));
      setBusy(false);
    }
  }

  return (
    <>
      {!sent ? (
        <form className="auth-form" onSubmit={request} noValidate>
          <label htmlFor="reset-email">Correo electrónico</label>
          <input
            id="reset-email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          {error && (
            <p className="auth-error" role="alert">
              {error}
            </p>
          )}
          <Button type="submit" disabled={busy}>
            {busy ? "Enviando…" : "Enviar código"}
          </Button>
        </form>
      ) : (
        <form className="auth-form" onSubmit={confirm} noValidate>
          <p className="muted" role="status">
            {notice}
          </p>
          <label htmlFor="reset-code">Código de 6 dígitos</label>
          <input
            id="reset-code"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            value={code}
            onChange={(event) =>
              setCode(event.target.value.replace(/\D/g, "").slice(0, 6))
            }
          />
          <label htmlFor="reset-password">Contraseña nueva</label>
          <PasswordField
            id="reset-password"
            autoComplete="new-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <small className="muted">
            Mínimo 12 caracteres. Al cambiarla se cerrarán tus otras sesiones.
          </small>
          {error && (
            <p className="auth-error" role="alert">
              {error}
            </p>
          )}
          <Button type="submit" disabled={busy}>
            {busy ? "Cambiando…" : "Cambiar contraseña"}
          </Button>
        </form>
      )}
      <p className="auth-toggle">
        {sent && (
          <>
            <button
              className="text-link"
              type="button"
              onClick={() => void request()}
              disabled={busy}
            >
              Enviar otro código
            </button>
            {" · "}
          </>
        )}
        <button className="text-link" type="button" onClick={onBack}>
          Volver a iniciar sesión
        </button>
      </p>
    </>
  );
}
