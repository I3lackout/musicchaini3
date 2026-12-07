/**
 * Zustand Store - Hot Path Safe
 * Direct Map mutation for zero React churn
 */

import { create } from 'zustand'
import type { GraphState, Node, Edge, FlowParticle, NodeUpdate, EdgeUpdate, FlowEvent } from '../types/graph'

export const useGraphStore = create<GraphState>()((set, get) => ({
  nodes: new Map(),
  edges: new Map(),
  flows: new Map(),
  camera: { x: 0, y: 0, zoom: 1 },
  render_mode: 'elite_core',
  
  // Node updates - direct Map mutation (hot path safe)
  updateNode: (update: Partial<Node> & { id: string }) => {
    const nodes = get().nodes
    const prev = nodes.get(update.id)
    if (!prev) return
    
    // Mutate directly - no set() call
    nodes.set(update.id, { ...prev, ...update })
  },
  
  // Edge updates - direct Map mutation
  updateEdge: ({ source, target, delta }: { source: string; target: string; delta: number }) => {
    const edges = get().edges
    const key = `${source}-${target}`
    const prev = edges.get(key)
    
    if (prev) {
      prev.weight += delta
    } else {
      edges.set(key, {
        id: key,
        source,
        target,
        weight: delta,
        flow_direction: 'unidirectional'
      })
    }
  },
  
  // Batch node updates (for initial load)
  updateNodes: (nodeUpdates: Node[]) => {
    const nodes = get().nodes
    nodeUpdates.forEach(node => {
      nodes.set(node.id, node)
    })
  },
  
  // Batch edge updates (for initial load)
  updateEdges: (edgeUpdates: Edge[]) => {
    const edges = get().edges
    edgeUpdates.forEach(edge => {
      edges.set(edge.id, edge)
    })
  },
  
  // Flow particle management
  addFlow: (flow: FlowParticle) => {
    const flows = get().flows
    const key = `${flow.source.x}-${flow.source.y}-${flow.target.x}-${flow.target.y}`
    
    if (!flows.has(key)) {
      flows.set(key, [])
    }
    
    flows.get(key)!.push(flow)
  },
  
  updateFlows: (deltaTime: number) => {
    const flows = get().flows
    const activeFlows: FlowParticle[] = []
    
    flows.forEach((flowList, key) => {
      const updatedFlows = flowList
        .map(flow => ({
          ...flow,
          progress: flow.progress + deltaTime * 0.02  // 2% per frame at 60fps
        }))
        .filter(flow => flow.progress < 1.0)
      
      if (updatedFlows.length > 0) {
        flows.set(key, updatedFlows)
        activeFlows.push(...updatedFlows)
      } else {
        flows.delete(key)  // Clean up finished flows
      }
    })
    
    return activeFlows
  },
  
  // Camera controls
  setCamera: (camera: Partial<GraphState['camera']>) => {
    set(state => ({
      camera: { ...state.camera, ...camera }
    }))
  },
  
  animateCamera: (target: { x: number; y: number; zoom?: number }) => {
    const currentCamera = get().camera
    const steps = 30  // 0.5 second animation at 60fps
    let step = 0
    
    const animate = () => {
      if (step >= steps) return
      
      const t = step / steps
      const easeT = t * t * (3 - 2 * t)  // Ease in-out cubic
      
      set(state => ({
        camera: {
          x: currentCamera.x + (target.x - currentCamera.x) * easeT,
          y: currentCamera.y + (target.y - currentCamera.y) * easeT,
          zoom: target.zoom !== undefined 
            ? currentCamera.zoom + (target.zoom - currentCamera.zoom) * easeT
            : currentCamera.zoom
        }
      }))
      
      step++
      requestAnimationFrame(animate)
    }
    
    animate()
  },
  
  // Render mode switching
  setRenderMode: (mode: GraphState['render_mode']) => {
    set({ render_mode: mode })
  },
  
  // Focus node
  focusNode: (nodeId: string) => {
    const node = get().nodes.get(nodeId)
    if (!node) return
    
    set(state => ({
      focused_node: nodeId,
      camera: {
        x: node.x,
        y: node.y,
        zoom: 1.5
      }
    }))
  },
  
  // WebSocket message handlers
  handleNodeUpdate: (update: NodeUpdate) => {
    get().updateNode(update)
  },
  
  handleEdgeUpdate: (update: EdgeUpdate) => {
    get().updateEdge({
      source: update.source,
      target: update.target,
      delta: update.delta_weight
    })
  },
  
  handleFlowEvent: (event: FlowEvent) => {
    const sourceNode = get().nodes.get(event.source)
    const targetNode = get().nodes.get(event.target)
    
    if (!sourceNode || !targetNode) return
    
    const flow: FlowParticle = {
      id: `${event.source}-${event.target}-${Date.now()}`,
      source: { x: sourceNode.x, y: sourceNode.y },
      target: { x: targetNode.x, y: targetNode.y },
      progress: 0,
      intensity: event.value,
      color: event.value > 5 ? '#FFD700' : '#FFFFFF',  // Gold for high value
      created: Date.now()
    }
    
    get().addFlow(flow)
  },
  
  // Reset state (for mode changes)
  resetFlows: () => {
    set(state => ({ flows: new Map() }))
  }
}))

// Selectors for optimized access
export const useNodes = () => useGraphStore(state => state.nodes)
export const useEdges = () => useGraphStore(state => state.edges)
export const useCamera = () => useGraphStore(state => state.camera)
export const useRenderMode = () => useGraphStore(state => state.render_mode)
export const useFocusedNode = () => useGraphStore(state => state.focused_node)

// Computed selectors
export const useTopNodes = (limit: number = 100) => {
  return useGraphStore(state => {
    return Array.from(state.nodes.values())
      .sort((a, b) => b.score - a.score)
      .slice(0, limit)
  })
}

export const useNodeById = (id: string) => {
  return useGraphStore(state => state.nodes.get(id))
}

export const useEdgesByNode = (nodeId: string) => {
  return useGraphStore(state => {
    return Array.from(state.edges.values())
      .filter(edge => edge.source === nodeId || edge.target === nodeId)
  })
}
