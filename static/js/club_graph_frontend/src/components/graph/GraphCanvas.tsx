/**
 * Graph Canvas Component - Never Re-renders Meaningfully
 * WebGL container with zero React bottlenecks
 */

import React, { useRef } from 'react'
import { useGraphRenderer } from '../../hooks/useGraphRenderer'
import { useGraphStream } from '../../hooks/useGraphStream'

export default function GraphCanvas() {
  const ref = useRef<HTMLDivElement>(null)
  
  // Initialize WebGL renderer (never re-renders)
  useGraphRenderer(ref)
  
  // Initialize WebSocket stream (direct store mutation)
  useGraphStream()
  
  return (
    <div
      ref={ref}
      style={{
        width: '100%',
        height: '100%',
        position: 'relative',
        background: 'radial-gradient(circle at center, #0a0a0f 0%, #1a1a2e 50%, #0f0f23 100%)'
      }}
    />
  )
}
