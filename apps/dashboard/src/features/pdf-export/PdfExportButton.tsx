"use client";

import { Printer } from "lucide-react";

export function PdfExportButton() {
  return (
    <button
      type="button"
      onClick={() => window.print()}
      className="no-print inline-flex items-center gap-2 rounded-lg border border-brass-gold/40 bg-brass-gold/10 px-3 py-2 text-xs font-semibold text-brass-gold transition-colors hover:bg-brass-gold/20"
    >
      <Printer className="h-3.5 w-3.5" />
      <span>Exportar Relatório Diretoria</span>
    </button>
  );
}
