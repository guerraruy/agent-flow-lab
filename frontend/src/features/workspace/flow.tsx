"use client";

import {
  BaseEdge, Controls, MarkerType, Position, ReactFlow, ReactFlowProvider,
  getSmoothStepPath, useReactFlow, type Edge, type EdgeProps, type FitViewOptions, type Node, type NodeProps,
} from "@xyflow/react";
import { Braces, Cable, Calculator, CodeXml, Cpu, Database, GitBranch, GitMerge, Grid2X2, Hand, Monitor, Package, Plug, Receipt, Route, Send, Server, ShieldCheck, Table2, Truck, Workflow as WorkflowIcon } from "lucide-react";
import { useEffect, useRef, useSyncExternalStore } from "react";

import { launchId, source, type Copy, type WorkflowId } from "../../lib/catalogue";
import type { ExecutionEvent } from "../../lib/execution-event";
import type { Workflow } from "./api";
import { componentLink, type Observations, type Selection } from "./observations";

const workflowNodes = {
  classify: { icon: Route, detail: "classifyHelp", x: 0, y: 0, tone: "violet" },
  lookup_order: { icon: Package, detail: "lookup_orderHelp", x: 225, y: 0, tone: "teal" },
  select_tools: { icon: GitBranch, detail: "select_toolsHelp", x: 450, y: 0, tone: "violet" },
  lookup_shipment: { icon: Truck, detail: "lookup_shipmentHelp", x: 675, y: 0, tone: "teal" },
  lookup_payment: { icon: Receipt, detail: "lookup_paymentHelp", x: 675, y: 112, tone: "teal" },
  validate_policy: { icon: ShieldCheck, detail: "validate_policyHelp", x: 450, y: 112, tone: "teal" },
  propose_action: { icon: Calculator, detail: "propose_actionHelp", x: 225, y: 112, tone: "teal" },
  await_approval: { icon: Hand, detail: "await_approvalHelp", x: 225, y: 224, tone: "amber" },
  record_action: { icon: Database, detail: "record_actionHelp", x: 450, y: 224, tone: "teal" },
  respond: { icon: Send, detail: "respondHelp", x: 0, y: 224, tone: "cyan" },
  validate_brief: { icon: ShieldCheck, detail: "validate_briefHelp", x: 0, y: 116, tone: "cyan" },
  market_analysis: { icon: Table2, detail: "market_analysisHelp", x: 225, y: 0, tone: "violet" },
  financial_analysis: { icon: Calculator, detail: "financial_analysisHelp", x: 225, y: 116, tone: "violet" },
  risk_analysis: { icon: ShieldCheck, detail: "risk_analysisHelp", x: 225, y: 232, tone: "violet" },
  aggregate_analysis: { icon: GitMerge, detail: "aggregate_analysisHelp", x: 450, y: 116, tone: "teal" },
  recommend_launch: { icon: Send, detail: "recommend_launchHelp", x: 450, y: 232, tone: "cyan" },
} as const;

const architectureNodes = {
  browser: { name: "browser", detail: "browserHelp", tech: "Next.js / SSE", icon: Monitor, x: 0, y: 0, tone: "cyan", file: "frontend/src/features/workspace/use-execution.ts" },
  fastapi: { name: "FastAPI", detail: "fastapiHelp", tech: "REST / SSE", icon: Server, x: 223, y: 0, tone: "cyan", file: "backend/app/api/runs.py" },
  langgraph: { name: "LangGraph", detail: "langgraphHelp", tech: "StateGraph", icon: GitBranch, x: 446, y: 0, tone: "violet", file: "backend/app/engine/manager.py" },
  simulation_model: { name: "simulation_model", detail: "simulation_modelHelp", tech: "SimulationModel", icon: Cpu, x: 690, y: 0, tone: "violet", file: "backend/app/engine/contracts.py" },
  python_tools: { name: "python_tools", detail: "python_toolsHelp", tech: "Python", icon: CodeXml, x: 223, y: 118, tone: "teal", file: "backend/app/workflows/support_policy.py" },
  mcp_client: { name: "mcp_client", detail: "mcp_clientHelp", tech: "tools/call", icon: Plug, x: 446, y: 118, tone: "mcp", file: "backend/app/integrations/support_mcp.py" },
  mcp_server: { name: "mcp_server", detail: "mcp_serverHelp", tech: "JSON-RPC · stdio", icon: Cable, x: 690, y: 118, tone: "mcp", file: "backend/app/integrations/support_mcp_server.py" },
  pandas: { name: "Pandas", detail: "pandasHelp", tech: "DataFrame", icon: Table2, x: 223, y: 118, tone: "teal", file: "backend/app/workflows/product_launch/analytics.py" },
  numpy: { name: "NumPy", detail: "numpyHelp", tech: "ndarray", icon: Grid2X2, x: 690, y: 118, tone: "teal", file: "backend/app/workflows/product_launch/analytics.py" },
  postgresql: { name: "PostgreSQL", detail: "postgresqlHelp", tech: "Psycopg / checkpoints", icon: Database, x: 446, y: 236, tone: "teal", file: "backend/app/engine/observation.py" },
} as const;

type DiagramNode = Node<{
  label: string;
  subtitle: string;
  icon: typeof Braces;
  tone: string;
  state: string;
  stateLabel: string;
  pulse: number | undefined;
  retried: boolean;
}, "lab">;

type DiagramEdge = Edge<{ active: boolean; seen: boolean; reverse: boolean; pulse: number | undefined; mcp: boolean; offset: number }, "signal">;

function LabNode({ data }: NodeProps<DiagramNode>) {
  const Icon = data.icon;
  return (
    <div className={`lab-node ${data.tone}`} data-state={data.state}>
      {ports.map(({ position }) => <i key={position} className={`lab-port ${position}`} aria-hidden="true" />)}
      {data.pulse && <i key={data.pulse} className="node-flash" aria-hidden="true" />}
      <span className="lab-node-icon"><Icon size={20} /></span>
      <span className="lab-node-title">{data.label}<small>{data.subtitle}</small></span>
      <span className="lab-node-state"><i className="state-dot" />{data.stateLabel}</span>
      {data.retried && <span className="lab-node-retry" aria-hidden="true">↻</span>}
    </div>
  );
}

function SignalEdge(props: EdgeProps<DiagramEdge>) {
  const { active, seen, reverse, pulse, mcp, offset } = props.data!;
  const [path] = getSmoothStepPath({ ...props, offset });
  const tone = mcp ? " mcp-signal" : "";
  return (
    <>
      <BaseEdge id={props.id} path={path} markerEnd={props.markerEnd}
        className={`signal-edge ${seen ? "seen" : ""}${tone}`} />
      {(active || pulse) && <path key={pulse ?? "active"} d={path} fill="none"
        className={`edge-packet ${reverse ? "reverse" : ""} ${active ? "continuous" : ""}${tone}`} />}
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
const mobileWorkflow: Record<string, [number, number]> = {
  classify: [0, 0], lookup_order: [230, 0], select_tools: [230, 103],
  lookup_shipment: [0, 103], lookup_payment: [0, 206], validate_policy: [230, 206],
  propose_action: [230, 309], await_approval: [230, 412], record_action: [0, 412],
  respond: [0, 515],
  validate_brief: [0, 104], market_analysis: [230, 0], financial_analysis: [230, 104],
  risk_analysis: [230, 208], aggregate_analysis: [0, 315], recommend_launch: [230, 315],
};
const mobileArchitecture: Record<string, [number, number]> = {
  browser: [0, 0], fastapi: [230, 0], langgraph: [230, 115],
  simulation_model: [0, 115], python_tools: [0, 230], postgresql: [0, 345],
  mcp_client: [230, 230], mcp_server: [230, 345],
  pandas: [230, 230], numpy: [230, 345],
};
function subscribeMobile(callback: () => void) {
  const media = window.matchMedia(mobileQuery);
  media.addEventListener("change", callback);
  return () => media.removeEventListener("change", callback);
}

export function selectionDetails(selection: Selection, copy: Copy, workflowId: WorkflowId) {
  const launch = workflowId === launchId;
  const launchFile = "backend/app/workflows/product_launch/graph.py";
  if (selection.kind === "node" && Object.hasOwn(workflowNodes, selection.id)) {
    const id = selection.id as keyof typeof workflowNodes;
    return { label: copy[id], detail: copy[workflowNodes[id].detail], url: `${source}/${launch ? launchFile : "backend/app/workflows/customer_support.py"}` };
  }
  if (selection.kind === "component" && Object.hasOwn(architectureNodes, selection.id)) {
    const entry = architectureNodes[selection.id as keyof typeof architectureNodes];
    const label = entry.name in copy ? copy[entry.name as keyof Copy] : entry.name;
    const file = launch && selection.id === "python_tools" ? "backend/app/workflows/product_launch/analytics.py" : entry.file;
    const detail = launch && selection.id === "python_tools" ? copy.launchPythonHelp : copy[entry.detail];
    return { label, detail, url: `${source}/${file}` };
  }
  return null;
}

function edge(id: string, from: string, to: string, handles: [Position, Position], recent?: ExecutionEvent, seen = false, active = false, offset = 14): DiagramEdge {
  const mcp = from === "mcp_client" && to === "mcp_server";
  return {
    id, source: from, target: to, sourceHandle: handles[0], targetHandle: handles[1],
    type: "signal", selectable: false,
    markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14, color: seen ? mcp ? "var(--mcp-ink)" : "var(--cyan)" : "var(--strong-line)" },
    data: { seen, active, mcp, offset, pulse: recent?.sequence, reverse: to !== "browser" && !!recent && !recent.type.endsWith(".started") && recent.type !== "route.selected" },
  };
}

function diagram(workflow: Workflow, architecture: boolean, mobile: boolean, obs: Observations, events: ExecutionEvent[], copy: Copy, selection: Selection | null) {
  const launch = workflow.id === launchId;
  const components = Object.keys(architectureNodes).filter((id) =>
    launch ? !id.startsWith("mcp_") : id !== "pandas" && id !== "numpy");
  const nodes: DiagramNode[] = (architecture ? components : workflow.nodes).map((id, index) => {
    const spec = architecture ? architectureNodes[id as keyof typeof architectureNodes] : workflowNodes[id as keyof typeof workflowNodes];
    const kind = architecture ? "component" : "node";
    const details = selectionDetails({ kind, id }, copy, workflow.id);
    const latest = id === "browser" ? events.at(-1) : obs.latest.get(id);
    const pulse = obs.recent.findLast((event) => architecture ? id === "browser" || event.component === id : event.node_id === id)?.sequence;
    const observed = [...obs.open].some((operation) => {
      const start = obs.starts.get(operation);
      return architecture ? start?.component === id : start?.type === "node.started" && start.node_id === id;
    });
    const status = observed ? "running"
      : latest?.status === "running" ? obs.end?.status ?? "running"
      : latest?.status ?? (!architecture && obs.end?.status === "completed" ? "skipped" : "pending");
    const desktop = launch && architecture && id === "python_tools" ? [446, 118] : [spec?.x ?? index * 210, spec?.y ?? 0];
    const [x, y] = (mobile ? (architecture ? mobileArchitecture : mobileWorkflow)[id] : undefined)
      ?? desktop;
    const retried = launch && events.some((event) => event.type === "retry.scheduled"
      && (architecture ? event.component === id : event.node_id === id));
    return {
      id, type: "lab", position: { x, y },
      width, height, handles,
      selected: selection?.kind === kind && selection.id === id,
      ariaRole: "button",
      domAttributes: { "aria-pressed": selection?.kind === kind && selection.id === id },
      ariaLabel: `${details?.label ?? id} · ${copy[status]}${retried ? ` · ${copy.retries}` : ""}`,
      data: { label: details?.label ?? id, subtitle: spec && "tech" in spec ? spec.tech : id,
        icon: spec?.icon ?? WorkflowIcon, tone: spec?.tone ?? "violet", state: status, stateLabel: copy[status], pulse, retried },
    };
  });

  if (architecture) {
    const connections: [string, string, Position, Position][] = [
      ["fastapi", "browser", Position.Left, Position.Right],
      ["fastapi", "langgraph", mobile ? Position.Bottom : Position.Right, mobile ? Position.Top : Position.Left],
      ["langgraph", "simulation_model", mobile ? Position.Left : Position.Right, mobile ? Position.Right : Position.Left],
      ["langgraph", "python_tools", Position.Bottom, mobile && launch ? Position.Right : Position.Top],
      ["langgraph", "pandas", Position.Bottom, Position.Top],
      ["langgraph", "numpy", mobile ? Position.Right : Position.Bottom, mobile ? Position.Right : Position.Top],
      ["langgraph", "mcp_client", Position.Bottom, Position.Top],
      ["mcp_client", "mcp_server", mobile ? Position.Bottom : Position.Right, mobile ? Position.Top : Position.Left],
      ["mcp_server", "postgresql", mobile ? Position.Left : Position.Bottom, Position.Right],
      ["python_tools", "postgresql", Position.Bottom, mobile ? Position.Top : Position.Left],
      ["langgraph", "postgresql", Position.Right, Position.Bottom],
    ];
    return { nodes, edges: connections.filter(([from, to]) => components.includes(from) && components.includes(to)
      && !(launch && from === "python_tools" && to === "postgresql")).map(([from, to, start, end]) => {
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

  const byId = new Map(nodes.map((node) => [node.id, node.position]));
  return { nodes, edges: workflow.edges.map(({ source, target }) => {
    const chosen = (event: ExecutionEvent) => event.type === "route.selected" && event.data.source === source && event.data.target === target;
    const from = byId.get(source)!;
    const to = byId.get(target)!;
    let handles: [Position, Position];
    if (from.y === to.y) {
      handles = from.x < to.x ? [Position.Right, Position.Left] : [Position.Left, Position.Right];
    } else if (from.x === to.x) {
      handles = from.y < to.y ? [Position.Bottom, Position.Top] : [Position.Top, Position.Bottom];
    } else {
      handles = from.x < to.x ? [Position.Right, Position.Top] : [Position.Bottom, Position.Right];
    }
    let offset = 14;
    if (launch) {
      if (source === "validate_brief") handles = [Position.Right, Position.Left];
      else if (target === "aggregate_analysis") handles = mobile
        ? [Position.Bottom, Position.Right] : [Position.Right, Position.Left];
      const active = events.some(chosen) && nodes.some((node) =>
        node.id === target && node.data.state === "running");
      return edge(`${source}-${target}`, source, target, handles, obs.recent.findLast(chosen), events.some(chosen), active);
    }
    if (target === "respond") {
      if (source === "classify") {
        handles = [Position.Left, Position.Left];
        offset = 22;
      } else if (source === "record_action" && !mobile) {
        handles = [Position.Bottom, Position.Bottom];
        offset = 23;
      } else if (source === "select_tools" && !mobile) {
        handles = [Position.Top, Position.Left];
      } else if (source === "validate_policy") {
        handles = [Position.Bottom, Position.Top];
      }
    }
    return edge(`${source}-${target}`, source, target, handles, obs.recent.findLast(chosen), events.some(chosen), false, offset);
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
    <div className="flow-canvas" data-view={architecture ? "architecture" : "workflow"} ref={canvas}>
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
