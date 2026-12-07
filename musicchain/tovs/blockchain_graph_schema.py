"""
Blockchain Graph Layer Schema (3i) - Economic Visualization Engine

Transforms ResourceEngine output into structured Chart.js datasets with burn visualization.
This converts static analytics into a multi-dimensional economic visualization system.

Core Concept:
- Each day becomes a multi-layered economic node
- Burn intensity becomes the primary system health indicator
- Activity, Economy, and Burn layers align for meaningful visualization
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
import math
from datetime import datetime, timedelta

from musicchain.core.ResourceEngine import ResourceEngine


@dataclass(frozen=True)
class EconomicLayer:
    """Immutable economic layer container for a single resource."""
    listener: float = 0.0
    creator: float = 0.0
    chain: float = 0.0
    net: float = 0.0
    
    @classmethod
    def from_flow(cls, flow: Dict[str, float], role: str) -> 'EconomicLayer':
        """Create EconomicLayer from ResourceEngine flow data."""
        return cls(
            listener=flow.get("listener", {}).get(role, 0.0),
            creator=flow.get("creator", {}).get(role, 0.0),
            chain=flow.get("chain", {}).get(role, 0.0),
            net=flow.get("net", {}).get(role, 0.0)
        )


@dataclass
class DailyEconomicNode:
    """
    Canonical daily data structure - base unit for blockchain visualization.
    
    Each node represents a complete economic state for a single day in the 13-day window.
    """
    day: int
    timestamp: datetime
    
    # User activity layer
    listenings: int = 0
    likes: int = 0
    boosts: int = 0
    follows: int = 0
    downloads: int = 0
    comments: int = 0
    
    # Economic layer (from ResourceEngine)
    economy: Dict[str, EconomicLayer] = field(default_factory=dict)
    
    # Derived structural metrics
    burn_intensity: float = 0.0
    pressure_index: float = 0.0
    
    # Metadata for governance
    interaction_count: int = 0
    total_playtime: float = 0.0
    
    def __post_init__(self):
        """Calculate derived metrics after initialization."""
        self._calculate_burn_intensity()
        self._calculate_pressure_index()
    
    def _calculate_burn_intensity(self):
        """Calculate burn intensity from economic layers."""
        mccc_net = abs(self.economy.get("mccc", EconomicLayer()).net)
        fuel_net = abs(self.economy.get("fuel", EconomicLayer()).net)
        gas_net = abs(self.economy.get("gas", EconomicLayer()).net)
        
        self.burn_intensity = mccc_net + fuel_net + gas_net
    
    def _calculate_pressure_index(self):
        """Calculate composite pressure index for system health."""
        # Weighted combination of burn and engagement
        engagement_score = (
            self.listenings * 0.05 +
            self.likes * 0.15 +
            self.boosts * 0.35 +
            self.follows * 0.25 +
            self.downloads * 0.15 +
            self.comments * 0.05
        )
        
        self.pressure_index = self.burn_intensity * 1.0 + engagement_score
    
    @classmethod
    def create_empty(cls, day: int, base_date: datetime) -> 'DailyEconomicNode':
        """Create an empty node for initialization."""
        return cls(
            day=day,
            timestamp=base_date + timedelta(days=day-1)
        )
    
    def add_interaction(self, interaction_type: str, count: int = 1):
        """Add interaction counts to the node."""
        interaction_map = {
            "listening": "listenings",
            "playtime": "listenings",
            "like": "likes",
            "boost": "boosts", 
            "follow": "follows",
            "download": "downloads",
            "comment": "comments"
        }
        
        field = interaction_map.get(interaction_type)
        if field:
            current_value = getattr(self, field, 0)
            setattr(self, field, current_value + count)
            self.interaction_count += count
    
    def add_playtime(self, seconds: float):
        """Add playtime and calculate economic impact."""
        self.total_playtime += seconds
        self.listenings += 1  # Each playtime session counts as a listening
        
        # Calculate economic flow from ResourceEngine
        flow = ResourceEngine.compute_full_flow(seconds)
        
        # Update economic layers
        if "mccc" not in self.economy:
            self.economy["mccc"] = EconomicLayer()
        if "fuel" not in self.economy:
            self.economy["fuel"] = EconomicLayer()
        if "gas" not in self.economy:
            self.economy["gas"] = EconomicLayer()
        
        # Add flow values to existing layers
        self.economy["mccc"] = EconomicLayer(
            listener=self.economy["mccc"].listener + flow["listener"]["mccc"],
            creator=self.economy["mccc"].creator + flow["creator"]["mccc"],
            chain=self.economy["mccc"].chain + flow["chain"]["mccc"],
            net=self.economy["mccc"].net + flow["net"]["mccc"]
        )
        
        self.economy["fuel"] = EconomicLayer(
            listener=self.economy["fuel"].listener + flow["listener"]["fuel"],
            creator=self.economy["fuel"].creator + flow["creator"]["fuel"],
            chain=self.economy["fuel"].chain + flow["chain"]["fuel"],
            net=self.economy["fuel"].net + flow["net"]["fuel"]
        )
        
        self.economy["gas"] = EconomicLayer(
            listener=self.economy["gas"].listener + flow["listener"]["gas"],
            creator=self.economy["gas"].creator + flow["creator"]["gas"],
            chain=self.economy["gas"].chain + flow["chain"]["gas"],
            net=self.economy["gas"].net + flow["net"]["gas"]
        )
        
        # Recalculate derived metrics
        self._calculate_burn_intensity()
        self._calculate_pressure_index()
    
    def add_interaction_economics(self, interaction_type: str, category: str = "track_interactions"):
        """Add interaction economic impact."""
        # Calculate economic flow from ResourceEngine
        flow = ResourceEngine.compute_interaction_flow(interaction_type, category)
        
        # Initialize economic layers if needed
        for resource in ["mccc", "fuel", "gas"]:
            if resource not in self.economy:
                self.economy[resource] = EconomicLayer()
        
        # Add interaction economic values
        for resource in ["mccc", "fuel", "gas"]:
            current_layer = self.economy[resource]
            self.economy[resource] = EconomicLayer(
                listener=current_layer.listener + flow["activist"][resource],
                creator=current_layer.creator + flow["creator"][resource],
                chain=current_layer.chain + flow["chain"][resource],
                net=current_layer.net + flow["net"][resource]
            )
        
        # Add interaction count
        self.add_interaction(interaction_type)
        
        # Recalculate derived metrics
        self._calculate_burn_intensity()
        self._calculate_pressure_index()


@dataclass
class TrackBlockchain:
    """
    13-day economic chain for a single track.
    
    Each track becomes a 13-node economic object with layered signals per day.
    """
    track_id: int
    track_title: str
    creator_id: int
    creator_name: str
    
    # 13-day window of economic nodes
    nodes: List[DailyEconomicNode] = field(default_factory=list)
    
    # Aggregate metrics
    total_burn: float = 0.0
    avg_burn: float = 0.0
    peak_burn_day: int = 0
    volatility_score: float = 0.0
    
    # System health indicators
    stability_score: float = 0.0
    engagement_momentum: float = 0.0
    
    def __post_init__(self):
        """Initialize 13-day window if empty."""
        if not self.nodes:
            base_date = datetime.now() - timedelta(days=12)  # 13 days ago
            self.nodes = [
                DailyEconomicNode.create_empty(day + 1, base_date)
                for day in range(13)
            ]
    
    def calculate_aggregates(self):
        """Calculate aggregate metrics across the 13-day window."""
        if not self.nodes:
            return
        
        burn_values = [node.burn_intensity for node in self.nodes]
        self.total_burn = sum(burn_values)
        self.avg_burn = self.total_burn / len(burn_values)
        self.peak_burn_day = burn_values.index(max(burn_values)) + 1
        
        # Calculate volatility (standard deviation of burn)
        if len(burn_values) > 1:
            mean = self.avg_burn
            variance = sum((x - mean) ** 2 for x in burn_values) / len(burn_values)
            self.volatility_score = math.sqrt(variance)
        
        # Calculate stability score (inverse of volatility, normalized)
        self.stability_score = 1.0 / (1.0 + self.volatility_score)
        
        # Calculate engagement momentum (recent vs early engagement)
        early_engagement = sum(node.interaction_count for node in self.nodes[:6])
        recent_engagement = sum(node.interaction_count for node in self.nodes[7:])
        total_engagement = early_engagement + recent_engagement
        
        if total_engagement > 0:
            self.engagement_momentum = (recent_engagement - early_engagement) / total_engagement
        else:
            self.engagement_momentum = 0.0
    
    def get_node_by_day(self, day: int) -> Optional[DailyEconomicNode]:
        """Get node by day number (1-13)."""
        if 1 <= day <= 13:
            return self.nodes[day - 1]
        return None
    
    def get_burn_trend(self) -> List[float]:
        """Get burn intensity trend across all days."""
        return [node.burn_intensity for node in self.nodes]
    
    def get_engagement_trend(self) -> List[int]:
        """Get engagement trend across all days."""
        return [node.interaction_count for node in self.nodes]


class BlockchainGraphSchema:
    """
    Core schema engine for converting blockchain data into Chart.js datasets.
    
    This is where the system transforms from economic data to visual layers.
    """
    
    @staticmethod
    def create_chartjs_schema(track_blockchains: List[TrackBlockchain]) -> Dict[str, Any]:
        """
        Convert track blockchains into Chart.js dataset schema.
        
        Returns:
            Complete Chart.js configuration with labels and datasets
        """
        if not track_blockchains:
            return {
                "labels": [],
                "datasets": []
            }
        
        # Create day labels
        labels = [f"D{day}" for day in range(1, 14)]
        
        datasets = []
        
        # Activity Layer Datasets
        activity_datasets = BlockchainGraphSchema._create_activity_datasets(track_blockchains, labels)
        datasets.extend(activity_datasets)
        
        # Economic Layer Datasets  
        economic_datasets = BlockchainGraphSchema._create_economic_datasets(track_blockchains, labels)
        datasets.extend(economic_datasets)
        
        # Burn Layer Dataset (PRIMARY SIGNAL)
        burn_dataset = BlockchainGraphSchema._create_burn_dataset(track_blockchains, labels)
        datasets.append(burn_dataset)
        
        return {
            "labels": labels,
            "datasets": datasets
        }
    
    @staticmethod
    def _create_activity_datasets(track_blockchains: List[TrackBlockchain], labels: List[str]) -> List[Dict[str, Any]]:
        """Create activity layer datasets for Chart.js."""
        datasets = []
        
        # Aggregate activity across all tracks per day
        for activity_type in ["listenings", "likes", "boosts", "follows", "downloads", "comments"]:
            data = []
            
            for day in range(1, 14):
                day_total = sum(
                    getattr(track.get_node_by_day(day), activity_type, 0) 
                    for track in track_blockchains
                )
                data.append(day_total)
            
            datasets.append({
                "label": activity_type.title(),
                "type": "line",
                "data": data,
                "borderColor": BlockchainGraphSchema._get_activity_color(activity_type),
                "backgroundColor": BlockchainGraphSchema._get_activity_color(activity_type, alpha=0.1),
                "yAxisID": "y_activity",
                "tension": 0.3
            })
        
        return datasets
    
    @staticmethod
    def _create_economic_datasets(track_blockchains: List[TrackBlockchain], labels: List[str]) -> List[Dict[str, Any]]:
        """Create economic layer datasets for Chart.js."""
        datasets = []
        
        # Aggregate economic flows across all tracks per day
        resources = ["mccc", "fuel", "gas"]
        roles = ["listener", "creator", "chain", "net"]
        
        for resource in resources:
            for role in roles:
                data = []
                
                for day in range(1, 14):
                    day_total = 0.0
                    
                    for track in track_blockchains:
                        node = track.get_node_by_day(day)
                        if node and resource in node.economy:
                            layer = node.economy[resource]
                            day_total += getattr(layer, role, 0.0)
                    
                    data.append(day_total)
                
                datasets.append({
                    "label": f"{resource.upper()} {role.title()}",
                    "type": role == "net" and "line" or "bar",
                    "data": data,
                    "borderColor": BlockchainGraphSchema._get_economic_color(resource, role),
                    "backgroundColor": BlockchainGraphSchema._get_economic_color(resource, role, alpha=0.3),
                    "yAxisID": "y_economic",
                    "stack": resource,
                    "hidden": role != "net"  # Only show net by default
                })
        
        return datasets
    
    @staticmethod
    def _create_burn_dataset(track_blockchains: List[TrackBlockchain], labels: List[str]) -> Dict[str, Any]:
        """Create burn intensity dataset - the primary system health indicator."""
        data = []
        
        for day in range(1, 14):
            day_total = sum(
                track.get_node_by_day(day).burn_intensity 
                for track in track_blockchains
            )
            data.append(day_total)
        
        return {
            "label": "Burn Intensity",
            "type": "line",
            "data": data,
            "borderColor": "rgba(255, 99, 132, 1)",
            "backgroundColor": "rgba(255, 99, 132, 0.1)",
            "borderWidth": 3,
            "yAxisID": "y_burn",
            "tension": 0.4,
            "pointRadius": 5,
            "pointHoverRadius": 8
        }
    
    @staticmethod
    def _get_activity_color(activity_type: str, alpha: float = 1.0) -> str:
        """Get color for activity type."""
        colors = {
            "listenings": f"rgba(54, 162, 235, {alpha})",
            "likes": f"rgba(255, 206, 86, {alpha})",
            "boosts": f"rgba(75, 192, 192, {alpha})",
            "follows": f"rgba(153, 102, 255, {alpha})",
            "downloads": f"rgba(255, 159, 64, {alpha})",
            "comments": f"rgba(201, 203, 207, {alpha})"
        }
        return colors.get(activity_type, f"rgba(128, 128, 128, {alpha})")
    
    @staticmethod
    def _get_economic_color(resource: str, role: str, alpha: float = 1.0) -> str:
        """Get color for economic resource and role."""
        base_colors = {
            "mccc": "255, 99, 132",    # Red
            "fuel": "54, 162, 235",     # Blue  
            "gas": "75, 192, 192"       # Green
        }
        
        role_alphas = {
            "listener": alpha,
            "creator": alpha * 0.8,
            "chain": alpha * 0.6,
            "net": alpha
        }
        
        base_color = base_colors.get(resource, "128, 128, 128")
        final_alpha = role_alphas.get(role, alpha)
        
        return f"rgba({base_color}, {final_alpha})"
    
    @staticmethod
    def create_chartjs_options() -> Dict[str, Any]:
        """Create Chart.js options for multi-axis visualization."""
        return {
            "responsive": True,
            "interaction": {
                "mode": "index",
                "intersect": False
            },
            "plugins": {
                "title": {
                    "display": True,
                    "text": "MusicChain Economic Blockchain - 13 Day Window"
                },
                "tooltip": {
                    "enabled": True,
                    "callbacks": {
                        "title": "function(context) { return 'Day ' + (context[0].dataIndex + 1); }"
                    }
                }
            },
            "scales": {
                "x": {
                    "display": True,
                    "title": {
                        "display": True,
                        "text": "13-Day Window"
                    }
                },
                "y_activity": {
                    "type": "linear",
                    "display": True,
                    "position": "left",
                    "title": {
                        "display": True,
                        "text": "Activity Count"
                    }
                },
                "y_economic": {
                    "type": "linear",
                    "display": True,
                    "position": "right",
                    "title": {
                        "display": True,
                        "text": "Economic Flow"
                    },
                    "grid": {
                        "drawOnChartArea": False
                    }
                },
                "y_burn": {
                    "type": "linear",
                    "display": True,
                    "position": "right",
                    "title": {
                        "display": True,
                        "text": "Burn Intensity"
                    },
                    "grid": {
                        "drawOnChartArea": False
                    }
                }
            }
        }


# Utility functions for blockchain graph system
def create_sample_blockchain_data() -> List[TrackBlockchain]:
    """Create sample blockchain data for testing."""
    tracks = []
    
    # Sample track 1 - Viral track with high burn
    track1 = TrackBlockchain(
        track_id=1,
        track_title="Summer Vibes",
        creator_id=101,
        creator_name="DJ Cool"
    )
    
    # Add sample data with varying burn patterns
    for day in range(1, 14):
        node = track1.get_node_by_day(day)
        # Simulate viral growth with burn spikes
        if day < 7:
            node.listenings = 50 + day * 20
            node.likes = 10 + day * 5
            node.boosts = 2 + day
        else:
            node.listenings = 200 - (day - 7) * 10
            node.likes = 40 - (day - 7) * 3
            node.boosts = 8 - (day - 7)
        
        # Add economic impact
        node.add_playtime(node.listenings * 180)  # 3 min avg per listening
        for _ in range(node.likes):
            node.add_interaction_economics("like")
        for _ in range(node.boosts):
            node.add_interaction_economics("boost")
    
    track1.calculate_aggregates()
    tracks.append(track1)
    
    # Sample track 2 - Stable track with low burn
    track2 = TrackBlockchain(
        track_id=2,
        track_title="Chill Moments",
        creator_id=102,
        creator_name="Ambient Artist"
    )
    
    for day in range(1, 14):
        node = track2.get_node_by_day(day)
        # Simulate stable engagement
        node.listenings = 30 + day * 2
        node.likes = 5 + day
        node.boosts = 1
        
        # Add economic impact
        node.add_playtime(node.listenings * 240)  # 4 min avg per listening
        for _ in range(node.likes):
            node.add_interaction_economics("like")
        for _ in range(node.boosts):
            node.add_interaction_economics("boost")
    
    track2.calculate_aggregates()
    tracks.append(track2)
    
    return tracks
