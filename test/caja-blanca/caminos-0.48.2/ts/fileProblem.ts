export const MAX_UPLOAD_BYTES = 50 * 1024 * 1024;
export const MAX_UPLOAD_LABEL = "50 MB";

export function fileProblem(file: File): string | null {
  const name = file.name.toLowerCase();
  if (/\.(xls|xlsm|xlsb)$/.test(name))
    return "Sólo se admiten libros .xlsx: guarda el archivo como «Libro de Excel (.xlsx)».";
  if (!/\.(csv|xlsx|pdf)$/.test(name))
    return "Selecciona un archivo CSV, un libro de Excel (.xlsx) o un PDF con tablas.";
  if (!file.size) return "El archivo está vacío.";
  if (file.size > MAX_UPLOAD_BYTES)
    return `El archivo debe tener como máximo ${MAX_UPLOAD_LABEL}.`;
  return null;
}
