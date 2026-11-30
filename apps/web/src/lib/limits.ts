/** Fase 34 (ADR-053): límites de carga, iguales a los de la API (`DATAFLOW_MAX_UPLOAD_BYTES`). */
export const MAX_UPLOAD_BYTES = 50 * 1024 * 1024;
export const MAX_UPLOAD_LABEL = "50 MB";
/** Archivos relacionados: cada uno hasta el límite y todos juntos hasta el doble. */
export const MAX_RELATED_TOTAL_BYTES = 2 * MAX_UPLOAD_BYTES;
export const MAX_RELATED_TOTAL_LABEL = "100 MB";
