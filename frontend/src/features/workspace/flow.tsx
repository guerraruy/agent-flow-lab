"use client";

import {
  BaseEdge, Controls, EdgeLabelRenderer, Handle, MarkerType, Position, ReactFlow, ReactFlowProvider,
  getSmoothStepPath, useReactFlow, type Edge, type EdgeProps, type FitViewOptions, type Node, type NodeProps,
} from "@xyflow/react";
import { Braces, Cable, Calculator, CodeXml, Cpu, Database, CalendarRange, Network, UsersRound, FilePenLine, FileCheck2, GitBranch, GitMerge, Grid2X2, Hand, Monitor, Package, Plug, Receipt, Route, Send, Server, ShieldCheck, Table2, Truck, Workflow as WorkflowIcon } from "lucide-react";
import { useEffect, useRef, useSyncExternalStore } from "react";

import { launchId, plannerId, qualityId, source, textLabel, type Copy, type WorkflowId } from "../../lib/catalogue";
import type { ExecutionEvent } from "../../lib/execution-event";
import type { Workflow } from "./api";
import { componentLink, type Observations, type Selection } from "./observations";

import { plannerRequest, plannerRoute } from "./planner";

const plannerNodes = {
  supervisor: { icon: Network, x: 250, y: 0, tone: "violet" },
  technical_specialist: { icon: CodeXml, x: 0, y: 170, tone: "violet" },
  resource_specialist: { icon: UsersRound, x: 250, y: 170, tone: "teal" },
  schedule_specialist: { icon: CalendarRange, x: 500, y: 170, tone: "cyan" },
  finish_plan: { icon: FileCheck2, x: 500, y: 0, tone: "cyan" },
} as const;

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
  generate_specification: { icon: FilePenLine, detail: "generate_specificationHelp", x: 0, y: 0, tone: "violet" },
  evaluate_specification: { icon: ShieldCheck, detail: "evaluate_specificationHelp", x: 285, y: 0, tone: "violet" },
  finish_review: { icon: FileCheck2, detail: "finish_reviewHelp", x: 285, y: 170, tone: "cyan" },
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
  openai: { name: "OpenAI", detail: "openaiHelp", tech: "Responses API", icon: Cpu, x: 690, y: 0, tone: "violet", file: "backend/app/integrations/openai_model.py" },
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
  delegated: boolean;
}, "lab">;

type DiagramEdge = Edge<{ active: boolean; seen: boolean; reverse: boolean; pulse: number | undefined; mcp: boolean; offset: number; label?: string; delegation?: "request" | "response" | "revision" }, "signal">;

function LabNode({ data }: NodeProps<DiagramNode>) {
  const Icon = data.icon;
  return (
    <div className={`lab-node ${data.tone}`} data-state={data.state} data-delegated={data.delegated}>
      {ports.flatMap((position) => (["source", "target"] as const).map((type) =>
        <Handle key={`${position}-${type}`} id={position} position={position} type={type}
          className="lab-port" isConnectable={false} aria-hidden="true" />
      ))}
      {data.pulse && <i key={data.pulse} className="node-flash" aria-hidden="true" />}
      <span className="lab-node-icon"><Icon size={20} /></span>
      <span className="lab-node-title">{data.label}<small>{data.subtitle}</small></span>
      <span className="lab-node-state"><i className="state-dot" />{data.stateLabel}</span>
      {data.retried && <span className="lab-node-retry" aria-hidden="true">↻</span>}
    </div>
  );
}

function SignalEdge(props: EdgeProps<DiagramEdge>) {
  const { active, seen, reverse, pulse, mcp, offset, label, delegation } = props.data!;
  const [step, x, y] = getSmoothStepPath({ ...props, offset });
  const { sourceX, sourceY, targetX, targetY } = props;
  const dx = targetX - sourceX;
  const dy = targetY - sourceY;
  const distance = Math.hypot(dx, dy) || 1;
  const path = delegation
    ? `M ${sourceX},${sourceY} Q ${(sourceX + targetX) / 2 - 27 * dy / distance},${(sourceY + targetY) / 2 + 27 * dx / distance} ${targetX},${targetY}`
    : step;
  const tone = mcp ? " mcp-signal" : label && props.source === "evaluate_specification" ? " feedback-signal" : delegation ? ` planner-${delegation}-signal` : "";
  return (
    <>
      <BaseEdge id={props.id} path={path} markerEnd={props.markerEnd}
        className={`signal-edge ${seen ? "seen" : ""}${tone}`} />
      {label && <EdgeLabelRenderer>
        <span className="feedback-edge-label" data-seen={seen}
          style={{ transform: `translate(-50%, -50%) translate(${x}px, ${y}px)` }}>{label}</span>
      </EdgeLabelRenderer>}
      {(active || pulse) && <path key={pulse ?? "active"} d={path} fill="none"
        className={`edge-packet ${reverse ? "reverse" : ""} ${active ? "continuous" : ""}${tone}`} />}
    </>
  );
}

const nodeTypes = { lab: LabNode };
const edgeTypes = { signal: SignalEdge };
const width = 186;
const height = 72;
const ports = [Position.Top, Position.Right, Position.Bottom, Position.Left];
const mobileFit: FitViewOptions = { padding: "18px", maxZoom: 1 };
const desktopFit: FitViewOptions = { padding: "34px", maxZoom: 1.13 };
const mobileQuery = "(max-width: 680px)";
const mobileWorkflow: Record<string, [number, number]> = {
  classify: [0, 0], lookup_order: [230, 0], select_tools: [230, 103],
  lookup_shipment: [0, 103], lookup_payment: [0, 206], validate_policy: [230, 206],
  propose_action: [230, 309], await_approval: [230, 412], record_action: [0, 412],
  respond: [0, 515],
  generate_specification: [0, 0], evaluate_specification: [250, 0], finish_review: [250, 170],
  supervisor: [0, 122], finish_plan: [0, 275],
  technical_specialist: [235, 0], resource_specialist: [235, 122], schedule_specialist: [235, 244],
  validate_brief: [0, 104], market_analysis: [230, 0], financial_analysis: [230, 104],
  risk_analysis: [230, 208], aggregate_analysis: [0, 315], recommend_launch: [230, 315],
};
const mobileArchitecture: Record<string, [number, number]> = {
  browser: [0, 0], fastapi: [230, 0], langgraph: [230, 115],
  simulation_model: [0, 115], openai: [0, 115], python_tools: [0, 230], postgresql: [0, 345],
  mcp_client: [230, 230], mcp_server: [230, 345],
  pandas: [230, 230], numpy: [230, 345],
};
function subscribeMobile(callback: () => void) {
  const media = window.matchMedia(mobileQuery);
  media.addEventListener("change", callback);
  return () => media.removeEventListener("change", callback);
}

export function selectionDetails(selection: Selection, copy: Copy, workflowId: WorkflowId) {
  const planner = workflowId === plannerId;
  const launch = workflowId === launchId;
  const quality = workflowId === qualityId;
  const workflowFile = launch ? "backend/app/workflows/product_launch/graph.py"
    : quality ? "backend/app/workflows/quality_review/graph.py" : "backend/app/workflows/customer_support.py";
  if (planner && selection.kind === "node" && Object.hasOwn(plannerNodes, selection.id)) {
    const id = selection.id as keyof typeof plannerNodes;
    return { label: copy.projectPlanner[id], detail: copy.projectPlanner[`${id}Help`],
      url: `${source}/backend/app/workflows/project_planner/graph.py` };
  }
  if (selection.kind === "node" && Object.hasOwn(workflowNodes, selection.id)) {
    const id = selection.id as keyof typeof workflowNodes;
    const file = id === "validate_policy" || id === "propose_action"
      ? "backend/app/workflows/support_policy.py" : workflowFile;
    return { label: copy[id], detail: copy[workflowNodes[id].detail], url: `${source}/${file}` };
  }
  if (selection.kind === "component" && Object.hasOwn(architectureNodes, selection.id)) {
    const entry = architectureNodes[selection.id as keyof typeof architectureNodes];
    const label = textLabel(copy, entry.name) ?? entry.name;
    const file = selection.id === "python_tools"
      ? launch ? "backend/app/workflows/product_launch/analytics.py"
        : quality ? "backend/app/workflows/quality_review/simulation.py"
        : planner ? "backend/app/workflows/project_planner/feasibility.py" : entry.file
      : entry.file;
    const detail = selection.id === "python_tools"
      ? launch ? copy.launchPythonHelp : quality ? copy.qualityPythonHelp : planner ? copy.projectPlanner.pythonHelp : copy[entry.detail]
      : copy[entry.detail];
    return { label, detail, url: `${source}/${file}` };
  }
  return null;
}

function edge(id: string, from: string, to: string, handles: [Position, Position], recent?: ExecutionEvent, seen = false, active = false, offset = 14, label?: string): DiagramEdge {
  const mcp = from === "mcp_client" && to === "mcp_server";
  return {
    id, source: from, target: to, sourceHandle: handles[0], targetHandle: handles[1],
    type: "signal", selectable: false,
    markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14, color: seen ? mcp ? "var(--mcp-ink)" : "var(--cyan)" : "var(--strong-line)" },
    data: { seen, active, mcp, offset, label, pulse: recent?.sequence, reverse: to !== "browser" && !!recent && !recent.type.endsWith(".started") && recent.type !== "route.selected" },
  };
}

function diagram(workflow: Workflow, architecture: boolean, mobile: boolean, obs: Observations, events: ExecutionEvent[], copy: Copy, selection: Selection | null, mode: "simulation" | "live") {
  const launch = workflow.id === launchId;
  const quality = workflow.id === qualityId;
  const planner = workflow.id === plannerId;
  const nonMcp = launch || quality || planner;
  const plannerSelection = planner && !architecture && !obs.end
    ? events.findLast((event) => plannerRequest(event)
      || (event.type === "route.selected" && event.data.target === "finish_plan"))
    : undefined;
  const live = (events[0]?.mode ?? mode) === "live";
  const components = Object.keys(architectureNodes).filter((id) =>
    (live ? id !== "simulation_model" : id !== "openai") && !(nonMcp && id.startsWith("mcp_")) && (launch || (id !== "pandas" && id !== "numpy")));
  const nodes: DiagramNode[] = (architecture ? components : workflow.nodes).map((id, index) => {
    const spec = architecture ? architectureNodes[id as keyof typeof architectureNodes] : planner ? plannerNodes[id as keyof typeof plannerNodes] : workflowNodes[id as keyof typeof workflowNodes];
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
    const desktop = (launch || planner) && architecture && id === "python_tools" ? [446, 118] : [spec?.x ?? index * 210, spec?.y ?? 0];
    const [x, y] = (mobile ? (architecture ? mobileArchitecture : mobileWorkflow)[id] : undefined)
      ?? desktop;
    const visits = (quality || planner) && !architecture
      ? events.filter((event) => event.type === "node.started" && event.node_id === id).length : 0;
    const subtitle = planner && !architecture ? (visits > 0 && id !== "finish_plan" ? `${copy.projectPlanner.visits} · ${visits}` : "")
      : visits && id !== "finish_review" ? `${copy.qualityIteration} ${visits}`
      : spec && "tech" in spec ? spec.tech : id;
    const retried = launch && events.some((event) => event.type === "retry.scheduled"
      && (architecture ? event.component === id : event.node_id === id));
    return {
      id, type: "lab", position: { x, y },
      width, height,
      // Preserve React Flow's measured port bounds when event data changes.
      measured: { width, height },
      selected: selection?.kind === kind && selection.id === id,
      ariaRole: "button",
      domAttributes: { "aria-pressed": selection?.kind === kind && selection.id === id },
      ariaLabel: `${details?.label ?? id} · ${copy[status]}${retried ? ` · ${copy.retries}` : ""}`,
      data: { label: details?.label ?? id, subtitle,
        icon: spec?.icon ?? WorkflowIcon, tone: spec?.tone ?? "violet", state: status, stateLabel: copy[status], pulse, retried, delegated: plannerSelection?.data.target === id },
    };
  });

  if (architecture) {
    const connections: [string, string, Position, Position][] = [
      ["fastapi", "browser", Position.Left, Position.Right],
      ["fastapi", "langgraph", mobile ? Position.Bottom : Position.Right, mobile ? Position.Top : Position.Left],
      ["langgraph", live ? "openai" : "simulation_model", mobile ? Position.Left : Position.Right, mobile ? Position.Right : Position.Left],
      ["langgraph", "python_tools", Position.Bottom, mobile && (launch || planner) ? Position.Right : Position.Top],
      ["langgraph", "pandas", Position.Bottom, Position.Top],
      ["langgraph", "numpy", mobile ? Position.Right : Position.Bottom, mobile ? Position.Right : Position.Top],
      ["langgraph", "mcp_client", Position.Bottom, Position.Top],
      ["mcp_client", "mcp_server", mobile ? Position.Bottom : Position.Right, mobile ? Position.Top : Position.Left],
      ["mcp_server", "postgresql", mobile ? Position.Left : Position.Bottom, Position.Right],
      ["python_tools", "postgresql", Position.Bottom, mobile ? Position.Top : Position.Left],
      ["langgraph", "postgresql", Position.Right, Position.Bottom],
    ];
    return { nodes, edges: connections.filter(([from, to]) => components.includes(from) && components.includes(to)
      && !(nonMcp && from === "python_tools" && to === "postgresql")).map(([from, to, start, end]) => {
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
    if (planner && target !== "finish_plan") {
      const returning = target === "supervisor";
      handles = mobile ? (returning ? [Position.Left, Position.Right] : [Position.Right, Position.Left])
        : (returning ? [Position.Top, Position.Bottom] : [Position.Bottom, Position.Top]);
      const latest = events.findLast(chosen);
      const signal = edge(`${source}-${target}`, source, target, handles, obs.recent.findLast(chosen), !!latest);
      signal.zIndex = plannerSelection?.data.target === (returning ? source : target) ? 2 : 0;
      signal.data!.delegation = returning ? "response" : latest && plannerRoute(latest)?.action === "revise" ? "revision" : "request";
      return signal;
    }
    let offset = 14;
    if (quality) {
      const feedback = source === "evaluate_specification" && target === "generate_specification";
      if (feedback) handles = [Position.Bottom, Position.Bottom];
      if (target === "finish_review") handles = [Position.Right, Position.Right];
      return edge(`${source}-${target}`, source, target, handles,
        obs.recent.findLast(chosen), events.some(chosen), false, feedback ? 42 : 14,
        feedback ? copy.qualityFeedback : undefined);
    }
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
    const label = source === "await_approval"
      ? target === "record_action" ? copy.approve : copy.reject
      : source === "validate_policy" && target === "propose_action" ? copy.eligiblePath : undefined;
    return edge(`${source}-${target}`, source, target, handles, obs.recent.findLast(chosen), events.some(chosen), false, offset, label);
  }) };

}

type FlowProps = {
  copy: Copy;
  workflow: Workflow;
  architecture: boolean;
  mode: "simulation" | "live";
  observations: Observations;
  events: ExecutionEvent[];
  selection: Selection | null;
  select: (selection: Selection) => void;
};

function Canvas({ copy, workflow, architecture, observations, events, selection, select, mode }: FlowProps) {
  const { fitView } = useReactFlow();
  const canvas = useRef<HTMLDivElement>(null);
  const mobile = useSyncExternalStore(subscribeMobile, () => window.matchMedia(mobileQuery).matches, () => false);
  const { nodes, edges } = diagram(workflow, architecture, mobile, observations, events, copy, selection, mode);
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
