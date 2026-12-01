"use client";

import {
  BaseEdge, Controls, MarkerType, Position, ReactFlow, ReactFlowProvider,
  getSmoothStepPath, useReactFlow, type Edge, type EdgeProps, type FitViewOptions, type Node, type NodeProps,
} from "@xyflow/react";
import { Braces, CodeXml, Cpu, Database, GitBranch, Monitor, Route, Send, Server, Workflow as WorkflowIcon } from "lucide-react";
import { useEffect, useRef, useSyncExternalStore } from "react";

import { source, type Copy } from "../../lib/catalogue";
import type { ExecutionEvent } from "../../lib/execution-event";
import type { Workflow } from "./api";
import { componentLink, type Observations, type Selection } from "./observations";

const workflowNodes = {
  classify: { icon: Route, detail: "classifyHelp", x: 0, y: 120, tone: "violet" },
  lookup_order: { icon: Database, detail: "lookup_orderHelp", x: 210, y: 0, tone: "teal" },
  respond: { icon: Send, detail: "respondHelp", x: 420, y: 120, tone: "cyan" },
} as const;

const architectureNodes = {
  browser: { name: "browser", detail: "browserHelp", tech: "Next.js / SSE", icon: Monitor, x: 0, y: 0, tone: "cyan", file: "backend/app/api/runs.py" },
  fastapi: { name: "FastAPI", detail: "fastapiHelp", tech: "REST / SSE", icon: Server, x: 210, y: 0, tone: "cyan", file: "backend/app/api/runs.py" },
  langgraph: { name: "LangGraph", detail: "langgraphHelp", tech: "StateGraph", icon: GitBranch, x: 420, y: 0, tone: "violet", file: "backend/app/engine/manager.py" },
  simulation_model: { name: "simulation_model", detail: "simulation_modelHelp", tech: "SimulationModel", icon: Cpu, x: 420, y: 115, tone: "violet", file: "backend/app/engine/contracts.py" },
  python_tools: { name: "python_tools", detail: "python_toolsHelp", tech: "get_order", icon: CodeXml, x: 210, y: 115, tone: "teal", file: "backend/app/workflows/customer_support.py" },
  postgresql: { name: "PostgreSQL", detail: "postgresqlHelp", tech: "Psycopg / checkpoints", icon: Database, x: 210, y: 230, tone: "teal", file: "backend/app/engine/observation.py" },
} as const;

type DiagramNode = Node<{
  label: string;
  subtitle: string;
  icon: typeof Braces;
  tone: string;
  state: string;
  stateLabel: string;
  pulse: number | undefined;
}, "lab">;

type DiagramEdge = Edge<{ active: boolean; seen: boolean; reverse: boolean; pulse: number | undefined }, "signal">;

function LabNode({ data }: NodeProps<DiagramNode>) {
  const Icon = data.icon;
  return (
    <div className={`lab-node ${data.tone}`} data-state={data.state}>
      {ports.map(({ position }) => <i key={position} className={`lab-port ${position}`} aria-hidden="true" />)}
      {data.pulse && <i key={data.pulse} className="node-flash" aria-hidden="true" />}
      <span className="lab-node-icon"><Icon size={20} /></span>
      <span className="lab-node-title">{data.label}<small>{data.subtitle}</small></span>
      <span className="lab-node-state"><i className="state-dot" />{data.stateLabel}</span>
    </div>
  );
}

function SignalEdge(props: EdgeProps<DiagramEdge>) {
  const [path] = getSmoothStepPath(props);
  const { active, seen, reverse, pulse } = props.data!;
  return (
    <>
      <BaseEdge id={props.id} path={path} markerEnd={props.markerEnd}
        className={seen ? "signal-edge seen" : "signal-edge"} />
      {(active || pulse) && <path key={pulse ?? "active"} d={path} fill="none"
        className={`edge-packet ${reverse ? "reverse" : ""} ${active ? "continuous" : ""}`} />}
    </>
  );
}

const nodeTypes = { lab: LabNode };
const edgeTypes = { signal: SignalEdge };
const width = 186;
const height = 72;
// Fixed-size read-only nodes provide stable geometry before DOM measurement.
const ports = [
  { position: Position.Top, x: width / 2, y: 0 },
  { position: Position.Right, x: width, y: height / 2 },
  { position: Position.Bottom, x: width / 2, y: height },
  { position: Position.Left, x: 0, y: height / 2 },
];
const handles: NonNullable<DiagramNode["handles"]> = ports.flatMap((port) => (
  (["source", "target"] as const).map((type) => ({ ...port, id: port.position, type, width: 0, height: 0 }))
));
const mobileFit: FitViewOptions = { padding: "18px", maxZoom: 1 };
const desktopFit: FitViewOptions = { padding: "34px", maxZoom: 1.13 };
const mobileQuery = "(max-width: 680px)";
const mobileWorkflow: Record<string, [number, number]> = { classify: [0, 0], lookup_order: [214, 100], respond: [0, 200] };
const mobileArchitecture: Record<string, [number, number]> = {
  browser: [0, 0], fastapi: [214, 0], langgraph: [214, 100],
  simulation_model: [0, 100], python_tools: [214, 200], postgresql: [0, 200],
};
function subscribeMobile(callback: () => void) {
  const media = window.matchMedia(mobileQuery);
  media.addEventListener("change", callback);
  return () => media.removeEventListener("change", callback);
}

export function selectionDetails(selection: Selection, copy: Copy) {
  if (selection.kind === "node" && Object.hasOwn(workflowNodes, selection.id)) {
    const id = selection.id as keyof typeof workflowNodes;
    return { label: copy[id], detail: copy[workflowNodes[id].detail], url: `${source}/backend/app/workflows/customer_support.py` };
  }
  if (selection.kind === "component" && Object.hasOwn(architectureNodes, selection.id)) {
    const entry = architectureNodes[selection.id as keyof typeof architectureNodes];
    const label = entry.name in copy ? copy[entry.name as keyof Copy] : entry.name;
    return { label, detail: copy[entry.detail], url: `${source}/${entry.file}` };
  }
  return null;
}

function edge(id: string, from: string, to: string, handles: [Position, Position], recent?: ExecutionEvent, seen = false, active = false): DiagramEdge {
  return {
    id, source: from, target: to, sourceHandle: handles[0], targetHandle: handles[1],
    type: "signal", selectable: false,
    markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14, color: seen ? "var(--cyan)" : "var(--strong-line)" },
    data: { seen, active, pulse: recent?.sequence, reverse: to !== "browser" && !!recent && !recent.type.endsWith(".started") && recent.type !== "route.selected" },
  };
}

function diagram(workflow: Workflow, architecture: boolean, mobile: boolean, obs: Observations, events: ExecutionEvent[], copy: Copy, selection: Selection | null) {
  const nodes: DiagramNode[] = (architecture ? Object.keys(architectureNodes) : workflow.nodes).map((id, index) => {
    const spec = architecture ? architectureNodes[id as keyof typeof architectureNodes] : workflowNodes[id as keyof typeof workflowNodes];
    const kind = architecture ? "component" : "node";
    const details = selectionDetails({ kind, id }, copy);
    const latest = id === "browser" ? events.at(-1) : obs.latest.get(id);
    const pulse = obs.recent.findLast((event) => architecture ? id === "browser" || event.component === id : event.node_id === id)?.sequence;
    const observed = [...obs.open].some((operation) => {
      const start = obs.starts.get(operation);
      return architecture ? start?.component === id : start?.type === "node.started" && start.node_id === id;
    });
    const status = observed ? "running"
      : latest?.status === "running" ? obs.end?.status ?? "running"
      : latest?.status ?? (!architecture && id === "lookup_order" && obs.route === "respond" ? "skipped" : "pending");
    const [x, y] = (mobile ? (architecture ? mobileArchitecture : mobileWorkflow)[id] : undefined)
      ?? [spec?.x ?? index * 210, spec?.y ?? 0];
    return {
      id, type: "lab", position: { x, y },
      width, height, handles,
      selected: selection?.kind === kind && selection.id === id,
      ariaRole: "button",
      domAttributes: { "aria-pressed": selection?.kind === kind && selection.id === id },
      ariaLabel: `${details?.label ?? id} · ${copy[status]}`,
      data: { label: details?.label ?? id, subtitle: spec && "tech" in spec ? spec.tech : id,
        icon: spec?.icon ?? WorkflowIcon, tone: spec?.tone ?? "violet", state: status, stateLabel: copy[status], pulse },
    };
  });

  if (architecture) {
    const connections: [string, string, Position, Position][] = [
      ["fastapi", "browser", Position.Left, Position.Right],
      ["fastapi", "langgraph", mobile ? Position.Bottom : Position.Right, mobile ? Position.Top : Position.Left],
      ["langgraph", "simulation_model", mobile ? Position.Left : Position.Bottom, mobile ? Position.Right : Position.Top],
      ["langgraph", "python_tools", mobile ? Position.Bottom : Position.Left, mobile ? Position.Top : Position.Right],
      ["python_tools", "postgresql", mobile ? Position.Left : Position.Bottom, mobile ? Position.Right : Position.Top],
      ["langgraph", "postgresql", mobile ? Position.Bottom : Position.Right, mobile ? Position.Top : Position.Right],
    ];
    return { nodes, edges: connections.map(([from, to, start, end]) => {
      const matches = (event: ExecutionEvent) => {
        if (to === "browser") return true; // Each received frame came from the actual SSE connection.
        const pair = componentLink(event, obs.starts);
        return pair?.[0] === from && pair[1] === to;
      };
      return edge(`${from}-${to}`, from, to, [start, end], obs.recent.findLast(matches), events.some(matches),
        to !== "browser" && [...obs.open].some((id) => {
          const event = obs.starts.get(id);
          return event && matches(event);
        }));
    }) };
  }

  return { nodes, edges: workflow.edges.map(({ source, target }) => {
    const chosen = (event: ExecutionEvent) => event.type === "route.selected" && event.data.source === source && event.data.target === target;
    // The only non-conditional connection in the current Support graph is
    // observed when lookup completes and the response node actually starts.
    const followsLookup = source === "lookup_order" && target === "respond" && obs.route === "lookup_order"
      && obs.latest.get("lookup_order")?.type === "node.completed";
    const arrived = (event: ExecutionEvent) => event.type === "node.started" && event.node_id === target;
    const used = events.some(chosen) || (followsLookup && events.some(arrived));
    const handles: [Position, Position] = target === "lookup_order"
      ? mobile ? [Position.Right, Position.Top] : [Position.Top, Position.Left]
      : source === "lookup_order"
        ? mobile ? [Position.Left, Position.Right] : [Position.Right, Position.Top]
        : mobile ? [Position.Bottom, Position.Top] : [Position.Right, Position.Left];
    const pulse = obs.recent.findLast((event) => chosen(event) || (!!used && arrived(event)));
    return edge(`${source}-${target}`, source, target, handles, pulse, used);
  }) };
}

type FlowProps = {
  copy: Copy;
  workflow: Workflow;
  architecture: boolean;
  observations: Observations;
  events: ExecutionEvent[];
  selection: Selection | null;
  select: (selection: Selection) => void;
};

function Canvas({ copy, workflow, architecture, observations, events, selection, select }: FlowProps) {
  const { fitView } = useReactFlow();
  const canvas = useRef<HTMLDivElement>(null);
  const mobile = useSyncExternalStore(subscribeMobile, () => window.matchMedia(mobileQuery).matches, () => false);
  const { nodes, edges } = diagram(workflow, architecture, mobile, observations, events, copy, selection);
  const fitOptions: FitViewOptions = mobile ? mobileFit : desktopFit;
  useEffect(() => {
    if (!canvas.current) return;
    const observer = new ResizeObserver(() => void fitView(fitOptions));
    observer.observe(canvas.current);
    return () => observer.disconnect();
  }, [fitView, fitOptions]);

  return (
    <div className="flow-canvas" ref={canvas}>
      <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} edgeTypes={edgeTypes}
        fitView fitViewOptions={fitOptions} minZoom={0.28} maxZoom={1.6} nodesDraggable={false}
        nodesConnectable={false} edgesFocusable={false} deleteKeyCode={null} zoomOnScroll={false}
        onNodeClick={(_, node) => select({ kind: architecture ? "component" : "node", id: node.id })}
        ariaLabelConfig={{
          "node.a11yDescription.default": copy.selectNode,
          "controls.ariaLabel": copy.graphControls,
          "controls.zoomIn.ariaLabel": copy.zoomIn,
          "controls.zoomOut.ariaLabel": copy.zoomOut,
          "controls.fitView.ariaLabel": copy.fit,
        }}
        onNodesChange={(changes) => {
          const selected = changes.getByType("select").find((change) => change.selected);
          if (selected) select({ kind: architecture ? "component" : "node", id: selected.id });
        }}>
        <Controls fitViewOptions={fitOptions} showInteractive={false} position="bottom-right" />
      </ReactFlow>
    </div>
  );
}

export function Flow(props: FlowProps) {
  return <ReactFlowProvider><Canvas {...props} /></ReactFlowProvider>;
}
