/**
 * WebSocket Hook - Ingestion Layer
 * Direct store mutation, no React state churn
 */

import { useEffect } from 'react'
import { useGraphStore } from '../store/graphStore'
import type { WebSocketMessage } from '../types/graph'

export function useGraphStream() {
  const updateNode = useGraphStore(state => state.handleNodeUpdate)
  const updateEdge = useGraphStore(state => state.handleEdgeUpdate)
  const handleFlow = useGraphStore(state => state.handleFlowEvent)
  
  useEffect(() => {
    const ws = new WebSocket(`wss://${window.location.host}/api/club/stream`)
    
    ws.onopen = () => {
      console.log('🔌 Connected to CLUB graph stream')
    }
    
    ws.onmessage = (msg) => {
      try {
        const data: WebSocketMessage = JSON.parse(msg.data)
        
        switch (data.type) {
          case 'node_update':
            updateNode(data)
            break
            
          case 'edge_update':
            updateEdge({
              source: data.source,
              target: data.target,
              delta: data.delta_weight
            })
            break
            
          case 'flow_event':
            handleFlow({
              source: data.source,
              target: data.target,
              value: data.value
            })
            break
            
          default:
            console.warn('Unknown message type:', data.type)
        }
      } catch (error) {
        console.error('Error parsing WebSocket message:', error)
      }
    }
    
    ws.onerror = (error) => {
      console.error('WebSocket error:', error)
    }
    
    ws.onclose = () => {
      console.log('🔌 Disconnected from CLUB graph stream')
    }
    
    return () => {
      ws.close()
    }
  }, [])
}
