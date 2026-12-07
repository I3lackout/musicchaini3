/**
 * Influence Gravity Physics Engine
 * Rich-get-richer physics with natural hierarchy formation
 */

import type { Node, Edge } from '../types/graph'

export class PhysicsEngine {
  private nodes: Map<string, Node>
  private edges: Map<string, Edge>
  private forces: Map<string, { x: number; y: number }>
  private maxForce = 2.0
  private gravityRadius = 300.0
  private damping = 0.95
  
  constructor() {
    this.nodes = new Map()
    this.edges = new Map()
    this.forces = new Map()
  }
  
  updateNodes(nodes: Map<string, Node>): void {
    this.nodes = nodes
  }
  
  updateEdges(edges: Map<string, Edge>): void {
    this.edges = edges
  }
  
  /**
   * Calculate influence gravity forces
   * Rich-get-richer physics: high-score nodes attract others
   */
  calculateForces(): void {
    this.forces.clear()
    
    const nodeArray = Array.from(this.nodes.values())
    
    for (let i = 0; i < nodeArray.length; i++) {
      const node = nodeArray[i]
      let forceX = 0
      let forceY = 0
      
      // Calculate gravity forces from all other nodes
      for (let j = 0; j < nodeArray.length; j++) {
        if (i === j) continue
        
        const other = nodeArray[j]
        const dx = other.x - node.x
        const dy = other.y - node.y
        const distance = Math.sqrt(dx * dx + dy * dy)
        
        if (distance < this.gravityRadius && distance > 0.1) {
          // Influence gravity model: F = (score^1.4 * centrality) / distance^2
          const influence = Math.pow(other.score + 1, 1.4) * other.centrality
          const force = influence / (distance * distance)
          
          // Apply force in direction of other node
          forceX += (dx / distance) * force
          forceY += (dy / distance) * force
        }
      }
      
      // Apply edge forces (spring-like connections)
      for (const edge of this.edges.values()) {
        if (edge.source === node.id || edge.target === node.id) {
          const otherId = edge.source === node.id ? edge.target : edge.source
          const other = this.nodes.get(otherId)
          
          if (other) {
            const dx = other.x - node.x
            const dy = other.y - node.y
            const distance = Math.sqrt(dx * dx + dy * dy)
            
            if (distance > 0.1) {
              // Spring force: F = k * distance
              const springConstant = 0.01
              const springForce = springConstant * distance
              
              forceX += (dx / distance) * springForce
              forceY += (dy / distance) * springForce
            }
          }
        }
      }
      
      // Apply force limits to prevent instability
      const forceMagnitude = Math.sqrt(forceX * forceX + forceY * forceY)
      if (forceMagnitude > this.maxForce) {
        const scale = this.maxForce / forceMagnitude
        forceX *= scale
        forceY *= scale
      }
      
      this.forces.set(node.id, { x: forceX, y: forceY })
    }
  }
  
  /**
   * Apply forces and update node positions
   * Creates natural hierarchy geometry
   */
  applyForces(deltaTime: number): void {
    const updatedNodes = new Map<string, Node>()
    
    for (const [nodeId, node] of this.nodes.entries()) {
      const force = this.forces.get(nodeId) || { x: 0, y: 0 }
      
      // Update velocity with damping
      const newVx = (node.vx + force.x * deltaTime) * this.damping
      const newVy = (node.vy + force.y * deltaTime) * this.damping
      
      // Update position
      const newX = node.x + newVx * deltaTime
      const newY = node.y + newVy * deltaTime
      
      // Boundary constraints
      const boundedX = Math.max(50, Math.min(750, newX))
      const boundedY = Math.max(50, Math.min(550, newY))
      
      updatedNodes.set(nodeId, {
        ...node,
        x: boundedX,
        y: boundedY,
        vx: newVx,
        vy: newVy
      })
    }
    
    this.nodes = updatedNodes
  }
  
  /**
   * Get cluster centers (elite circles)
   * High-density regions become attractors
   */
  getClusterCenters(): Array<{ x: number; y: number; strength: number; memberCount: number }> {
    const clusters: Array<{ x: number; y: number; strength: number; memberCount: number }> = []
    const visited = new Set<string>()
    
    // Simple density-based clustering
    for (const node of this.nodes.values()) {
      if (visited.has(node.id)) continue
      
      // Find nearby nodes within cluster radius
      const clusterRadius = 150.0
      const nearbyNodes: Node[] = []
      
      for (const other of this.nodes.values()) {
        const dx = other.x - node.x
        const dy = other.y - node.y
        const distance = Math.sqrt(dx * dx + dy * dy)
        
        if (distance < clusterRadius) {
          nearbyNodes.push(other)
        }
      }
      
      if (nearbyNodes.length >= 3) { // Minimum cluster size
        // Calculate cluster center and strength
        let centerX = 0, centerY = 0
        let totalScore = 0
        let totalCentrality = 0
        
        for (const nearby of nearbyNodes) {
          centerX += nearby.x
          centerY += nearby.y
          totalScore += nearby.score
          totalCentrality += nearby.centrality
          visited.add(nearby.id)
        }
        
        centerX /= nearbyNodes.length
        centerY /= nearbyNodes.length
        
        const avgScore = totalScore / nearbyNodes.length
        const avgCentrality = totalCentrality / nearbyNodes.length
        
        // Cluster strength calculation
        const strength = Math.log(avgScore + 1) * avgCentrality * nearbyNodes.length
        
        clusters.push({
          x: centerX,
          y: centerY,
          strength,
          memberCount: nearbyNodes.length
        })
      }
    }
    
    // Sort by strength
    return clusters.sort((a, b) => b.strength - a.strength)
  }
  
  /**
   * Get gravity wells (rich-get-richer zones)
   * Areas where influence accumulates
   */
  getGravityWells(): Array<{ x: number; y: number; intensity: number; radius: number }> {
    const wells: Array<{ x: number; y: number; intensity: number; radius: number }> = []
    const gridSize = 100
    const grid: Map<string, { count: number; totalScore: number; totalCentrality: number }> = new Map()
    
    // Create density grid
    for (const node of this.nodes.values()) {
      const gridX = Math.floor(node.x / gridSize)
      const gridY = Math.floor(node.y / gridSize)
      const key = `${gridX},${gridY}`
      
      const cell = grid.get(key) || { count: 0, totalScore: 0, totalCentrality: 0 }
      cell.count++
      cell.totalScore += node.score
      cell.totalCentrality += node.centrality
      
      grid.set(key, cell)
    }
    
    // Find high-density regions
    for (const [key, cell] of grid.entries()) {
      if (cell.count >= 2) { // Minimum nodes for gravity well
        const [gridX, gridY] = key.split(',').map(Number)
        
        // Calculate well properties
        const centerX = gridX * gridSize + gridSize / 2
        const centerY = gridY * gridSize + gridSize / 2
        
        const avgScore = cell.totalScore / cell.count
        const avgCentrality = cell.totalCentrality / cell.count
        
        // Well intensity based on density and influence
        const intensity = avgScore * avgCentrality * cell.count
        const radius = Math.sqrt(cell.count) * 50 // Scale with cluster size
        
        wells.push({
          x: centerX,
          y: centerY,
          intensity,
          radius
        })
      }
    }
    
    // Sort by intensity
    return wells.sort((a, b) => b.intensity - a.intensity).slice(0, 5) // Top 5 wells
  }
  
  /**
   * Apply decay to inactive nodes
   * Fallen elites fade and disappear
   */
  applyDecay(currentTime: number): void {
    const decayedNodes = new Map<string, Node>()
    
    for (const [nodeId, node] of this.nodes.entries()) {
      const daysInactive = (currentTime - node.last_active) / (1000 * 60 * 60 * 24)
      
      if (daysInactive > 7) { // Start decay after 7 days
        const decayRate = 0.1 // 10% decay per day
        const decayFactor = Math.exp(-decayRate * (daysInactive - 7))
        
        // Apply decay to score and centrality
        const decayedScore = node.score * decayFactor
        const decayedCentrality = node.centrality * decayFactor
        
        // Update node state
        decayedNodes.set(nodeId, {
          ...node,
          score: decayedScore,
          centrality: decayedCentrality,
          lifecycle_state: this.getLifecycleState(daysInactive, decayFactor)
        })
      } else {
        decayedNodes.set(nodeId, node)
      }
    }
    
    this.nodes = decayedNodes
  }
  
  private getLifecycleState(daysInactive: number, decayFactor: number): 'rising' | 'stable' | 'declining' | 'fallen' {
    if (daysInactive < 1 && decayFactor > 0.9) {
      return 'rising'
    } else if (daysInactive < 3 && decayFactor > 0.7) {
      return 'stable'
    } else if (daysInactive < 7 && decayFactor > 0.5) {
      return 'declining'
    } else {
      return 'fallen'
    }
  }
  
  /**
   * Get physics state for rendering
   */
  getPhysicsState(): {
    nodes: Map<string, Node>
    forces: Map<string, { x: number; y: number }>
    clusterCenters: Array<{ x: number; y: number; strength: number; memberCount: number }>
    gravityWells: Array<{ x: number; y: number; intensity: number; radius: number }>
  } {
    return {
      nodes: this.nodes,
      forces: this.forces,
      clusterCenters: this.getClusterCenters(),
      gravityWells: this.getGravityWells()
    }
  }
}
