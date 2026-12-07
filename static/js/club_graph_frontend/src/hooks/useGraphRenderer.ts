/**
 * Graph Renderer Hook - The Heart
 * 60fps render loop with requestAnimationFrame
 */

import { useEffect, useRef } from 'react'
import { useGraphStore } from '../store/graphStore'
import { GraphEngine } from '../engine/graphEngine'
import type { Node, Edge } from '../types/graph'

export function useGraphRenderer(containerRef: React.RefObject<HTMLElement>) {
  const engineRef = useRef<GraphEngine | null>(null)
  const animationRef = useRef<number>(0)
  const runningRef = useRef<boolean>(false)
  
  // Get store state once per frame
  const getStore = useGraphStore.getState
  
  useEffect(() => {
    if (!containerRef.current) return
    
    // Initialize WebGL engine
    engineRef.current = new GraphEngine(containerRef.current)
    runningRef.current = true
    
    let lastTime = performance.now()
    
    function loop() {
      if (!runningRef.current) return
      
      const currentTime = performance.now()
      const deltaTime = (currentTime - lastTime) / 1000  // Convert to seconds
      lastTime = currentTime
      
      const state = getStore()
      
      // Update flows (particle animation)
      const activeFlows = state.updateFlows(deltaTime)
      
      // Update engine with current state
      state.nodes.forEach((node: Node) => {
        engineRef.current?.updateNode(node)
      })
      
      state.edges.forEach((edge: Edge) => {
        engineRef.current?.updateEdge(edge)
      })
      
      // Update camera
      engineRef.current?.updateCamera(state.camera)
      
      // Render frame
      engineRef.current?.render(currentTime / 1000)
      
      // Continue loop
      animationRef.current = requestAnimationFrame(loop)
    }
    
    loop()
    
    return () => {
      runningRef.current = false
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current)
      }
      engineRef.current?.dispose()
    }
  }, [])
  
  // Expose engine reference for external controls
  return {
    engine: engineRef.current,
    isRunning: runningRef.current
  }
}
