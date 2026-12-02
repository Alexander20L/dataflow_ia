"use client";
import { useEffect, useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowRight, LockKeyhole, Workflow } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, errorMessage, requireData } from "@/lib/api";
import { useAuth } from "./auth-provider";
import { VerifyEmailScreen } from "./verify-email";
import { PasswordField } from "./password-field";
import { PasswordResetForm } from "./password-reset";

// Direcciones que sólo sirven para entrar: con la sesión abierta no son una página de la
// aplicación, así que se cambian por el inicio en vez de mostrar «Página no encontrada».
const ACCESS_PATHS = new Set(["/login", "/register"]);

export function AuthGate({ children }: { children: ReactNode }) {
  const { session, loading, error, retry } = useAuth();
  const path = usePathname();
  const router = useRouter();
  const leaveAccessPath = !!session && ACCESS_PATHS.has(path);
  useEffect(() => {
    if (leaveAccessPath) router.replace("/");
  }, [leaveAccessPath, router]);
  if (loading || leaveAccessPath)
    return (
      <main className="loading-screen" aria-label="Verificando sesión">
        <div className="skeleton" />
        <div className="skeleton" />
      </main>
    );
  if (error)
    return (
      <main className="auth-page">
        <section className="panel auth-card">
          <h1>No pudimos conectar</h1>
          <p>{errorMessage(error)}</p>
          <Button onClick={retry}>Volver a intentar</Button>
        </section>
      </main>
    );
  // Fase 35: una cuenta sin verificar sólo ve la pantalla del código.
  if (session && !session.email_verified) return <VerifyEmailScreen />;
  if (session) return children;
  return <AuthScreen startInRegister={path === "/register"} />;
}

function AuthScreen({ startInRegister }: { startInRegister: boolean }) {
  const [register, setRegister] = useState(startInRegister);
  // Fase 36: «¿Olvidaste tu contraseña?» abre el cambio con un código por correo.
  const [resetting, setResetting] = useState(false);
  return (
    <main className="auth-page">
      <div className="auth-intro">
        <span className="brand-icon">
          <Workflow size={28} />
        </span>
        <span className="eyebrow">DATAFLOW AI</span>
        <h1>
          Tus datos.
          <br />
          Tu próximo hallazgo.
        </h1>
        <p>
          Un espacio de análisis con control, claridad y evidencia en cada paso.
        </p>
        <div className="info-banner">
          <LockKeyhole size={19} />
          <span>
            Tus proyectos y CSV se guardan en tu cuenta. El perfil y la calidad
            se calculan con evidencia; el copiloto de IA sólo propone y cada
            cifra sale de un resultado calculado.
          </span>
        </div>
      </div>
      <section className="panel auth-card">
        <h2>
          {resetting
            ? "Recupera tu contraseña"
            : register
              ? "Crea tu cuenta"
              : "Bienvenido de nuevo"}
        </h2>
        <p>
          {resetting
            ? "Te enviaremos un código a tu correo para elegir una contraseña nueva."
            : register
              ? "Comienza con tu espacio personal de trabajo."
              : "Inicia sesión para acceder a tus proyectos."}
        </p>
        {resetting ? (
          <PasswordResetForm onBack={() => setResetting(false)} />
        ) : (
          <>
            <AuthForm
              key={String(register)}
              registerMode={register}
              onForgot={() => setResetting(true)}
            />
            <p className="auth-toggle">
              {register ? "¿Ya tienes cuenta?" : "¿Es tu primera vez?"}{" "}
              <button
                className="text-link"
                onClick={() => setRegister(!register)}
              >
                {register ? "Inicia sesión" : "Crear cuenta"}
              </button>
            </p>
          </>
        )}
      </section>
    </main>
  );
}

function AuthForm({
  registerMode,
  onForgot,
}: {
  registerMode: boolean;
  onForgot: () => void;
}) {
  const { acceptSession } = useAuth();
  const [error, setError] = useState("");
  const schema = z
    .object({
      name: z.string().trim().max(80),
      email: z.email("Escribe un correo válido."),
      password: z
        .string()
        .min(
          registerMode ? 12 : 1,
          registerMode
            ? "Utiliza al menos 12 caracteres."
            : "Escribe tu contraseña.",
        )
        .max(128),
    })
    .refine((v) => !registerMode || v.name.length >= 2, {
      path: ["name"],
      message: "Escribe al menos 2 caracteres.",
    });
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", email: "", password: "" },
  });
  async function submit(values: z.infer<typeof schema>) {
    setError("");
    try {
      const result = registerMode
        ? await api.POST("/api/v1/auth/register", { body: values })
        : await api.POST("/api/v1/auth/login", {
            body: { email: values.email, password: values.password },
          });
      await acceptSession(requireData(result));
    } catch (error) {
      setError(errorMessage(error));
    }
  }
  return (
    <form className="auth-form" onSubmit={handleSubmit(submit)}>
      {registerMode && (
        <>
          <label htmlFor="auth-name">Nombre</label>
          <input
            id="auth-name"
            autoComplete="name"
            {...register("name")}
            aria-invalid={!!errors.name}
          />
          {errors.name && <p className="field-error">{errors.name.message}</p>}
        </>
      )}
      <label htmlFor="auth-email">Correo electrónico</label>
      <input
        id="auth-email"
        type="email"
        autoComplete="email"
        {...register("email")}
        aria-invalid={!!errors.email}
      />
      {errors.email && <p className="field-error">{errors.email.message}</p>}
      <label htmlFor="auth-password">Contraseña</label>
      <PasswordField
        id="auth-password"
        autoComplete={registerMode ? "new-password" : "current-password"}
        {...register("password")}
        aria-invalid={!!errors.password}
      />
      {errors.password && (
        <p className="field-error">{errors.password.message}</p>
      )}
      {!registerMode && (
        <button
          type="button"
          className="text-link forgot-link"
          onClick={onForgot}
        >
          ¿Olvidaste tu contraseña?
        </button>
      )}
      {registerMode && (
        <small className="muted">
          Mínimo 12 caracteres. No reutilices contraseñas.
        </small>
      )}
      {error && (
        <p className="auth-error" role="alert">
          {error}
        </p>
      )}
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting
          ? "Conectando…"
          : registerMode
            ? "Crear cuenta"
            : "Iniciar sesión"}
        <ArrowRight size={16} />
      </Button>
    </form>
  );
}
