import { test } from "node:test";
import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import { fileProblem, MAX_UPLOAD_BYTES } from "./fileProblem.ts";

type Caso = { camino: string; recorrido: string; entrada: string; nombre: string; tamano: number; esperado: string | null };
const MB = 1024 * 1024;
const casos: Caso[] = [
  { camino: "C1", recorrido: "1-2-3", entrada: "ventas.xls (10 KB)", nombre: "ventas.xls", tamano: 10240, esperado: "Sólo se admiten libros .xlsx: guarda el archivo como «Libro de Excel (.xlsx)»." },
  { camino: "C2", recorrido: "1-2-4-5", entrada: "notas.txt (10 KB)", nombre: "notas.txt", tamano: 10240, esperado: "Selecciona un archivo CSV, un libro de Excel (.xlsx) o un PDF con tablas." },
  { camino: "C3", recorrido: "1-2-4-6-7", entrada: "vacio.csv (0 bytes)", nombre: "vacio.csv", tamano: 0, esperado: "El archivo está vacío." },
  { camino: "C4", recorrido: "1-2-4-6-8-9", entrada: "grande.csv (50 MB + 1 byte)", nombre: "grande.csv", tamano: 50 * MB + 1, esperado: "El archivo debe tener como máximo 50 MB." },
  { camino: "C5", recorrido: "1-2-4-6-8-10", entrada: "ventas.csv (10 KB)", nombre: "ventas.csv", tamano: 10240, esperado: null },
  { camino: "C6", recorrido: "1-2-4-6-8-10 (límite)", entrada: "DATOS.CSV (50 MB exactos)", nombre: "DATOS.CSV", tamano: 50 * MB, esperado: null },
];
const salida: object[] = [];
for (const c of casos) {
  test(`${c.camino} ${c.entrada}`, () => {
    const obtenido = fileProblem({ name: c.nombre, size: c.tamano } as File);
    salida.push({ esc: "fileProblem", camino: c.camino, recorrido: c.recorrido, entrada: c.entrada, esperado: String(c.esperado), obtenido: String(obtenido), ok: obtenido === c.esperado });
    assert.equal(obtenido, c.esperado);
  });
}
test.after(() => {
  assert.equal(MAX_UPLOAD_BYTES, 50 * MB);
  writeFileSync("casos_ts.json", JSON.stringify(salida, null, 1));
});
