import type { ReactNode } from "react";

function renderInlineMarkdown(text: string): ReactNode[] {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
  return tokens.map((token, idx) => {
    if (token.startsWith("**") && token.endsWith("**")) {
      return (
        <strong key={idx} className="font-semibold text-salt-100">
          {token.slice(2, -2)}
        </strong>
      );
    }
    if (token.startsWith("`") && token.endsWith("`")) {
      return (
        <code
          key={idx}
          className="tabular-nums rounded bg-abyss-950 px-1.5 py-0.5 text-[11px] text-sonar-cyan"
        >
          {token.slice(1, -1)}
        </code>
      );
    }
    if (token.startsWith("*") && token.endsWith("*")) {
      return (
        <em key={idx} className="italic text-salt-400">
          {token.slice(1, -1)}
        </em>
      );
    }
    return <span key={idx}>{token}</span>;
  });
}

function parsePipeRow(raw: string): string[] {
  const trimmed = raw.trim().replace(/^\|/, "").replace(/\|$/, "");
  return trimmed.split("|").map((cell) => cell.trim());
}

interface MarkdownBriefingProps {
  markdown: string;
}

export function MarkdownBriefing({ markdown }: MarkdownBriefingProps) {
  if (!markdown.trim()) {
    return (
      <p className="text-xs text-salt-400">
        Arquivo <code>data/warehouse/insights_semana.md</code> não encontrado. Execute o notebook
        analítico ou clique em Sincronizar API.
      </p>
    );
  }

  const lines = markdown.split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let idx = 0;

  while (idx < lines.length) {
    const line = lines[idx]?.trim() ?? "";
    if (!line) {
      idx += 1;
      continue;
    }

    // Pula a tabela de compliance duplicada do markdown (já exibida com destaque acima)
    if (
      line.startsWith("## 3. Auditoria de Compliance") ||
      line.startsWith("## 4. Auditoria de Compliance")
    ) {
      idx += 1;
      while (idx < lines.length && !(lines[idx]?.trim() ?? "").startsWith("## ")) {
        idx += 1;
      }
      continue;
    }

    if (line.startsWith("# ")) {
      blocks.push(
        <h3 key={`h1-${idx}`} className="text-base font-bold text-brass-gold">
          {renderInlineMarkdown(line.slice(2))}
        </h3>
      );
      idx += 1;
    } else if (line.startsWith("## ")) {
      blocks.push(
        <h4
          key={`h2-${idx}`}
          className="mt-5 border-b border-abyss-800 pb-1 text-xs font-bold uppercase tracking-wider text-sonar-cyan"
        >
          {renderInlineMarkdown(line.slice(3))}
        </h4>
      );
      idx += 1;
    } else if (line.startsWith("|")) {
      const tableLines: string[] = [];
      while (idx < lines.length && (lines[idx]?.trim() ?? "").startsWith("|")) {
        tableLines.push((lines[idx] ?? "").trim());
        idx += 1;
      }
      const headerCells = tableLines[0] ? parsePipeRow(tableLines[0]) : [];
      const bodyRows = tableLines
        .slice(1)
        .filter((r) => !/^\|?[\s:-]+\|/.test(r))
        .map(parsePipeRow);

      blocks.push(
        <div key={`tbl-${idx}`} className="my-2 overflow-x-auto rounded-lg border border-abyss-800">
          <table className="w-full text-left text-xs">
            <thead className="bg-abyss-950/80">
              <tr className="border-b border-abyss-800 text-[11px] uppercase tracking-wider text-salt-400">
                {headerCells.map((h, i) => (
                  <th key={i} className="px-2.5 py-2">
                    {renderInlineMarkdown(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-abyss-800/60 tabular-nums">
              {bodyRows.map((cells, rIdx) => (
                <tr key={rIdx} className="hover:bg-abyss-950/60">
                  {cells.map((c, cIdx) => (
                    <td key={cIdx} className="px-2.5 py-2 text-salt-100/90">
                      {renderInlineMarkdown(c)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    } else if (/^[-*]\s+/.test(line)) {
      const items: string[] = [];
      while (idx < lines.length && /^[-*]\s+/.test((lines[idx] ?? "").trim())) {
        items.push((lines[idx] ?? "").trim().replace(/^[-*]\s+/, ""));
        idx += 1;
      }
      blocks.push(
        <ul key={`ul-${idx}`} className="ml-4 list-disc space-y-1.5 text-xs text-salt-100/90">
          {items.map((item, i) => (
            <li key={i} className="leading-relaxed">
              {renderInlineMarkdown(item)}
            </li>
          ))}
        </ul>
      );
    } else if (/^\d+\.\s+/.test(line)) {
      const items: string[] = [];
      while (idx < lines.length && /^\d+\.\s+/.test((lines[idx] ?? "").trim())) {
        items.push((lines[idx] ?? "").trim().replace(/^\d+\.\s+/, ""));
        idx += 1;
      }
      blocks.push(
        <ol key={`ol-${idx}`} className="ml-4 list-decimal space-y-2 text-xs text-salt-100/90">
          {items.map((item, i) => (
            <li key={i} className="leading-relaxed">
              {renderInlineMarkdown(item)}
            </li>
          ))}
        </ol>
      );
    } else {
      blocks.push(
        <p key={`p-${idx}`} className="text-xs leading-relaxed text-salt-400">
          {renderInlineMarkdown(line)}
        </p>
      );
      idx += 1;
    }
  }

  return <div className="space-y-2.5">{blocks}</div>;
}
