import type { ReactNode } from "react";

/** Mini-renderizador seguro (sin HTML): **negrita**, *cursiva*, viñetas y citas [S1] clicables. */
function inline(text: string, onCite: (n: number) => void, key: string): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|\[S\d+\])/g;
  let last = 0, i = 0, m: RegExpExecArray | null;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const tok = m[0];
    if (tok.startsWith("**")) out.push(<strong key={`${key}b${i}`}>{tok.slice(2, -2)}</strong>);
    else if (tok.startsWith("[S")) {
      const n = Number(tok.slice(2, -1));
      out.push(<button key={`${key}c${i}`} type="button" onClick={() => onCite(n)} aria-label={`Ver fuente ${n}`}
        className="mx-0.5 rounded-md bg-acc/25 px-1.5 text-xs font-semibold text-acc hover:bg-acc/40">{n}</button>);
    } else out.push(<em key={`${key}i${i}`}>{tok.slice(1, -1)}</em>);
    last = m.index + tok.length; i++;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

export function RichText({ text, onCite }: { text: string; onCite: (n: number) => void }) {
  const lines = text.split("\n");
  const blocks: ReactNode[] = [];
  let list: ReactNode[] = [];
  const flush = () => { if (list.length) { blocks.push(<ul key={`ul${blocks.length}`} className="my-2 list-disc space-y-1.5 pl-5">{list}</ul>); list = []; } };
  lines.forEach((ln, i) => {
    const bullet = /^\s*[•\-*]\s+/.exec(ln);
    if (bullet) list.push(<li key={i}>{inline(ln.slice(bullet[0].length), onCite, `l${i}`)}</li>);
    else { flush(); if (ln.trim()) blocks.push(<p key={i} className="my-1.5">{inline(ln, onCite, `p${i}`)}</p>); }
  });
  flush();
  return <>{blocks}</>;
}
