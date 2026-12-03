"use client";
import { useState, type FormEvent } from "react";
import { MailCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, errorMessage, requireData } from "@/lib/api";
import { useAuth } from "./auth-provider";

/** Fase 35 (ADR-054): una cuenta nueva escribe el código de 6 dígitos que recibió por correo
 * antes de usar la aplicación. Puede pedir otro código o salir para usar otra cuenta. */
export function VerifyEmailScreen() {
  const { session, acceptSession, logout } = useAuth();
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState<"verify" | "resend" | "logout" | null>(null);
  const valid = /^\d{6}$/.test(code);

  async function verify(event: FormEvent) {
    event.preventDefault();
    if (!valid) {
      setError("Escribe los 6 dígitos del código.");
      return;
    }
    setBusy("verify");
    setError("");
    setNotice("");
    try {
      const result = await api.POST("/api/v1/auth/email-verification", {
        body: { code },
      });
      await acceptSession(requireData(result));
    } catch (failure) {
      setError(errorMessage(failure));
      setBusy(null);
    }
  }

  async function resend() {
    setBusy("resend");
    setError("");
    setNotice("");
    try {
      const result = await api.POST("/api/v1/auth/email-verification/resend");
      if (!result.response.ok) requireData(result);
      setCode("");
      setNotice(
        "Te enviamos un código nuevo. El anterior ya no sirve; revisa también la carpeta de spam.",
      );
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(null);
    }
  }

  async function leave() {
    setBusy("logout");
    try {
      await logout();
    } catch (failure) {
      setError(errorMessage(failure));
      setBusy(null);
    }
  }

  return (
    <main className="auth-page">
      <section className="panel auth-card" aria-labelledby="verify-email-title">
        <span className="brand-icon">
          <MailCheck size={24} />
        </span>
        <h2 id="verify-email-title">Verifica tu correo</h2>
        <p>
          Enviamos un código de 6 dígitos a{" "}
          <strong>{session?.user.email}</strong>. Escríbelo para empezar a usar
          DataFlow AI. Caduca en 15 minutos.
        </p>
        <form className="auth-form" onSubmit={verify} noValidate>
          <label htmlFor="verify-code">Código de verificación</label>
          <input
            id="verify-code"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            value={code}
            onChange={(event) =>
              setCode(event.target.value.replace(/\D/g, "").slice(0, 6))
            }
            aria-invalid={!!error}
          />
          {error && (
            <p className="auth-error" role="alert">
              {error}
            </p>
          )}
          {notice && (
            <p className="muted" role="status">
              {notice}
            </p>
          )}
          <Button type="submit" disabled={!!busy}>
            {busy === "verify" ? "Verificando…" : "Verificar correo"}
          </Button>
        </form>
        <p className="auth-toggle">
          ¿No te llegó?{" "}
          <button
            className="text-link"
            onClick={resend}
            disabled={!!busy}
            type="button"
          >
            {busy === "resend" ? "Enviando…" : "Enviar otro código"}
          </button>
          {" · "}
          <button
            className="text-link"
            onClick={leave}
            disabled={!!busy}
            type="button"
          >
            Usar otra cuenta
          </button>
        </p>
      </section>
    </main>
  );
}
