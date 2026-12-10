"use client";

import { useState } from "react";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/lib/api";
import { exactNumber } from "@/features/ingestion/automatic-analysis";
import { useDashboardRecords, type FilterRequest } from "./api";

const PAGE = 25;

/** Fase 39 (ADR-058): «Ver los registros» con filtros muestra los registros que forman la cifra
 * filtrada, no la tabla entera. */
export function FilteredRecords({
  versionId,
  request,
  filters,
  onClose,
}: {
  versionId: string;
  request: FilterRequest;
  filters: string[];
  onClose: () => void;
}) {
  const [offset, setOffset] = useState(0);
  const records = useDashboardRecords(versionId, request, offset, PAGE);
  const page = records.data;
  const total = page?.total ?? 0;
  return (
    <Dialog title="Registros de la cifra filtrada" onClose={onClose}>
      <div className="filtered-records">
        <p className="muted">
          {page
            ? `${exactNumber(String(total))} ${total === 1 ? "registro cumple" : "registros cumplen"} los filtros: ${filters.join(" · ")}.`
            : "Buscando los registros…"}
        </p>
        {records.error && (
          <p className="auth-error" role="alert">
            {errorMessage(records.error)}
          </p>
        )}
        {page && page.rows.length > 0 && (
          <div className="table-scroll" tabIndex={0}>
            <table
              className="data-table records-table"
              aria-label="Registros filtrados"
            >
              <thead>
                <tr>
                  <th scope="col">#</th>
                  {page.columns.map((column) => (
                    <th key={column} scope="col">
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {page.rows.map((row) => (
                  <tr key={row.row_number}>
                    <td>{row.row_number}</td>
                    {page.columns.map((column) => (
                      <td key={column}>
                        {row.values[column] ?? (
                          <span className="null-cell">nulo</span>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {page && total > PAGE && (
          <div className="table-footer">
            <Button
              variant="outline"
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - PAGE))}
            >
              Anterior
            </Button>
            <span>
              Página {Math.floor(offset / PAGE) + 1} de{" "}
              {Math.ceil(total / PAGE)}
            </span>
            <Button
              variant="outline"
              disabled={offset + PAGE >= total}
              onClick={() => setOffset(offset + PAGE)}
            >
              Siguiente
            </Button>
          </div>
        )}
      </div>
    </Dialog>
  );
}
