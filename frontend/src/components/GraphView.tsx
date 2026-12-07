import cytoscape, { type Core } from "cytoscape";
import { useEffect, useRef } from "react";
import { PALETTE, useTheme } from "../lib/theme";
import type { GraphEdge, GraphNode } from "../lib/types";
import { domainVar, heat } from "../lib/utils";

interface Props {
  nodes: GraphNode[]; edges: GraphEdge[]; colorBy?: "domain" | "maturity"; selected?: string | null;
  onSelect?: (id: string) => void; height?: number | string; label?: string;
}

export function GraphView({ nodes, edges, colorBy = "domain", selected, onSelect, height = 520, label = "Grafo de conocimiento" }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);
  const sel = useRef(onSelect);
  sel.current = onSelect;
  const { theme } = useTheme();

  useEffect(() => {
    if (!box.current) return;
    const P = PALETTE[theme];
    const v = (n: string) => P[n.replace("--", "") as keyof typeof P];
    const color = (n: GraphNode) => {
      if (n.type === "control") return colorBy === "maturity" && n.applicable !== false ? heat(n.maturity ?? 0) : n.domain ? v(domainVar(n.domain)) : v("--mut");
      return { amenaza: v("--bad"), riesgo: v("--fis"), activo: v("--mut"), clausula: v("--acc") }[n.type];
    };
    const ids = new Set(nodes.map((n) => n.id));
    cy.current?.destroy();
    const inst = cytoscape({
      container: box.current,
      elements: [
        ...nodes.map((n) => ({ data: { id: n.id, label: n.type === "control" ? n.id : n.label.length > 24 ? n.label.slice(0, 23) + "…" : n.label, type: n.type, color: color(n), size: n.type === "control" ? 20 + (n.maturity ?? 2) * 3 : 30 } })),
        ...edges.filter((e) => ids.has(e.source) && ids.has(e.target)).map((e, i) => ({ data: { id: `e${i}`, source: e.source, target: e.target, rel: e.rel } })),
      ],
      style: [
        { selector: "node", style: { "background-color": "data(color)", width: "data(size)", height: "data(size)", label: "data(label)", color: v("--ink"), "font-size": 9, "text-valign": "bottom", "text-margin-y": 4, "text-outline-width": 2, "text-outline-color": v("--bg"), "border-width": 1.5, "border-color": v("--ink"), "border-opacity": 0.35 } },
        { selector: 'node[type="amenaza"]', style: { shape: "diamond" } },
        { selector: 'node[type="riesgo"]', style: { shape: "hexagon" } },
        { selector: 'node[type="activo"]', style: { shape: "round-rectangle" } },
        { selector: 'node[type="clausula"]', style: { shape: "tag" } },
        { selector: "edge", style: { width: 1, "line-color": v("--mut"), "line-opacity": 0.45, "curve-style": "bezier", "target-arrow-shape": "triangle", "target-arrow-color": v("--mut"), "arrow-scale": 0.7 } },
        { selector: 'edge[rel="relacionado_con"]', style: { "line-style": "dashed" } },
        { selector: ".dim", style: { opacity: 0.12 } },
        { selector: ".hl", style: { opacity: 1 } },
        { selector: "edge.hl", style: { width: 2, "line-color": v("--acc2"), "target-arrow-color": v("--acc2"), label: "data(rel)", "font-size": 8, color: v("--ink"), "text-background-color": v("--bg"), "text-background-opacity": 0.8 } },
        { selector: "node.sel", style: { "border-width": 4, "border-color": v("--acc2"), "border-opacity": 1 } },
      ],
      layout: { name: "cose", animate: false, nodeRepulsion: () => 12000, idealEdgeLength: () => 75, padding: 24, randomize: true, numIter: 1200 } as cytoscape.LayoutOptions,
      minZoom: 0.25, maxZoom: 3, wheelSensitivity: 0.25,
    });
    inst.on("tap", "node", (e) => sel.current?.(e.target.id()));
    cy.current = inst;
    return () => { inst.destroy(); cy.current = null; };
  }, [nodes, edges, colorBy, theme]);

  useEffect(() => {
    const c = cy.current;
    if (!c) return;
    c.elements().removeClass("dim hl sel");
    if (selected && c.getElementById(selected).nonempty()) {
      const n = c.getElementById(selected);
      const hood = n.closedNeighborhood();
      c.elements().not(hood).addClass("dim");
      hood.addClass("hl");
      n.addClass("sel");
    }
  }, [selected, nodes, edges, colorBy, theme]);

  return <div ref={box} role="img" aria-label={`${label}: ${nodes.length} nodos y ${edges.length} relaciones. Hay una lista equivalente debajo.`} style={{ height }} className="w-full rounded-xl border border-line/15 bg-bg2/60" />;
}
