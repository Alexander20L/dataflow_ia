/** Proxy de transporte same-origin; las reglas y la autorización pertenecen a FastAPI. */
import { MAX_UPLOAD_BYTES } from "@/lib/limits";

export const runtime = "nodejs";

async function proxy(
  request: Request,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path } = await context.params;
  const base = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
  const url = new URL(
    `/api/v1/${path.map(encodeURIComponent).join("/")}`,
    base,
  );
  url.search = new URL(request.url).search;
  const headers = new Headers();
  for (const name of [
    "content-type",
    "cookie",
    "origin",
    "x-csrf-token",
    "x-correlation-id",
    "idempotency-key",
    // La IP de la persona que pone Caddy en producción; la API sólo la cree si llega desde
    // su red interna (FORWARDED_ALLOW_IPS, ADR-052) y la usa en los límites de intentos.
    "x-forwarded-for",
  ]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  // CSV (…/imports) y Excel (…/imports/xlsx y …/imports/xlsx/inspect, Fase 12A).
  const isCsvUpload =
    request.method === "POST" &&
    path[0] === "projects" &&
    path[2] === "imports" &&
    (path.length === 3 ||
      (path[3] === "xlsx" &&
        (path.length === 4 || (path.length === 5 && path[4] === "inspect"))));
  // Fase 31: de 2 a 5 archivos relacionados en base64 (hasta dos veces el límite de uno), con
  // proyecto (…/imports/related y …/inspect) o sin él (imports/related/inspect, «Ver esquema»).
  const isRelatedUpload =
    request.method === "POST" &&
    ((path[0] === "projects" &&
      path[2] === "imports" &&
      path[3] === "related" &&
      (path.length === 4 || (path.length === 5 && path[4] === "inspect"))) ||
      (path.length === 3 &&
        path[0] === "imports" &&
        path[1] === "related" &&
        path[2] === "inspect"));
  // Copias de una base (Fases 18B y 31), lectura de archivos relacionados y, desde la Fase 34,
  // archivos de hasta 50 MB: pueden tardar más.
  const isSlowImport =
    isRelatedUpload ||
    isCsvUpload ||
    (request.method === "POST" &&
      path[0] === "projects" &&
      path[2] === "imports" &&
      (path[3] === "sqlserver" || path[3] === "postgresql") &&
      (path.length === 4 || (path.length === 5 && path[4] === "inspect")));
  const isSemanticSave =
    request.method === "POST" &&
    path.length === 3 &&
    path[0] === "representations" &&
    path[2] === "semantic-contracts";
  // Fase 34: igual que la API, 50 MB por archivo y, en base64, tres veces eso para los
  // relacionados (dos veces el límite en total).
  const maximumBody = isRelatedUpload
    ? 3 * MAX_UPLOAD_BYTES + 65536
    : isCsvUpload
      ? MAX_UPLOAD_BYTES
      : isSemanticSave
        ? 2 * 1024 * 1024
        : 65536;
  let body: Uint8Array | undefined;
  if (!["GET", "HEAD"].includes(request.method) && request.body) {
    const reader = request.body.getReader();
    const chunks: Uint8Array[] = [];
    let length = 0;
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      length += chunk.value.byteLength;
      if (length > maximumBody) {
        await reader.cancel();
        return Response.json(
          {
            code: "BODY_TOO_LARGE",
            message: "La solicitud excede el límite permitido.",
          },
          { status: 413 },
        );
      }
      chunks.push(chunk.value);
    }
    body = new Uint8Array(length);
    let offset = 0;
    for (const chunk of chunks) {
      body.set(chunk, offset);
      offset += chunk.byteLength;
    }
  }
  try {
    const upstream = await fetch(url, {
      method: request.method,
      headers,
      body: body as BodyInit | undefined,
      cache: "no-store",
      redirect: "manual",
      signal: AbortSignal.any([
        request.signal,
        AbortSignal.timeout(isSlowImport ? 60000 : 15000),
      ]),
    });
    const outgoing = new Headers({ "cache-control": "no-store" });
    for (const name of [
      "content-type",
      "x-correlation-id",
      "x-content-type-options",
      "content-disposition",
    ]) {
      const value = upstream.headers.get(name);
      if (value) outgoing.set(name, value);
    }
    for (const cookie of upstream.headers.getSetCookie())
      outgoing.append("set-cookie", cookie);
    return new Response(upstream.body, {
      status: upstream.status,
      headers: outgoing,
    });
  } catch {
    return Response.json(
      {
        code: "API_UNAVAILABLE",
        message:
          "No pudimos conectar con la API. Comprueba que el backend está ejecutándose.",
      },
      { status: 503, headers: { "cache-control": "no-store" } },
    );
  }
}

export { proxy as GET, proxy as POST, proxy as PATCH };
