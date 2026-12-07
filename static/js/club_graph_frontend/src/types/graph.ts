/**
 * Graph Types - Strict, No Drift
 * Production-grade type definitions for High-Society visualization
 */

export type Node = {
  id: string
  score: number
  centrality: number
  velocity: number
  tier: string
  x: number
  y: number
  trend?: 'up' | 'down' | 'stable'
  acceleration?: number  // Second derivative for prediction
  predicted?: boolean  // Predicted elite status
  last_active: number
}

export type Edge = {
  id: string
  source: string
  target: string
  weight: number
  flow_direction?: 'bidirectional' | 'unidirectional'
  recency?: number  // Decay factor for opacity
}

export type FlowParticle = {
  id: string
  source: { x: number; y: number }
  target: { x: number; y: number }
  progress: number
  intensity: number
  color: string
  created: number
}

export type GraphState = {
  nodes: Map<string, Node>
  edges: Map<string, Edge>
  flows: Map<string, FlowParticle[]>
  camera: {
    x: number
    y: number
    zoom: number
    target?: { x: number; y: number; zoom?: number }
  }
  render_mode: 'elite_core' | 'ego_graph' | 'live_flow'
  focused_node?: string
}

export type GraphUpdate = {
  type: 'node_update' | 'edge_update' | 'flow_event' | 'prediction_update'
  timestamp: number
}

export type NodeUpdate = GraphUpdate & {
  id: string
  score?: number
  centrality?: number
  velocity?: number
  acceleration?: number
  tier?: string
  predicted?: boolean
}

export type EdgeUpdate = GraphUpdate & {
  source: string
  target: string
  delta_weight: number
}

export type FlowEvent = GraphUpdate & {
  source: string
  target: string
  value: number
}

export type PredictionUpdate = GraphUpdate & {
  id: string
  prediction_score: number
  acceleration: number
  centrality_delta: number
}

// API Response Types
export type GraphApiResponse = {
  nodes: Node[]
  edges: Edge[]
  graph_metadata: {
    total_nodes: number
    total_edges: number
    render_mode: string
    performance_tier: string
  }
  timestamp: number
}

export type FlowApiResponse = {
  flows: Array<{
    source_id: number
    target_id: number
    total_flow: number
    event_count: number
    top_contributors: Array<{
      user_id: number
      contribution: number
    }>
  }>
  date: string
  total_flows: number
  timestamp: number
}

export type WebSocketMessage = NodeUpdate | EdgeUpdate | FlowEvent | PredictionUpdate

// Utility types for rendering
export type RenderNode = Node & {
  size: number  // Computed from score
  glow: number  // Computed from velocity
  color: string  // Computed from tier
}

export type RenderEdge = Edge & {
  thickness: number  // Computed from weight
  opacity: number   // Computed from recency
  flow_speed: number  // Computed from intensity
}

// Shader uniform types
export type NodeShaderUniforms = {
  score: number        // normalized [0,1]
  centrality: number   // normalized
  velocity: number     // score delta
  baseColor: [number, number, number]
  time: number
}

export type EdgeShaderUniforms = {
  time: number
  strength: number
  color: [number, number, number]
  flowDirection: number  // 0-1 for animation
}

export type CameraMode = {
  type: 'elite_core' | 'ego_graph' | 'live_flow'
  config: {
    max_nodes?: number
    center_node?: string
    flow_date?: string
  }
}
