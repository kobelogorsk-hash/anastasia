#!/usr/bin/env python3
"""
Weather Bureau Game - A weather prediction and management simulation game.
Built with PyQt5, featuring a 5x5 map, economic agents, interventions, and environmental consequences.
"""

import sys
import json
import random
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Tuple, Optional
from enum import Enum

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QGraphicsView, QGraphicsScene, QGraphicsRectItem,
    QTableWidget, QTableWidgetItem, QLabel, QPushButton, QSpinBox,
    QProgressBar, QStatusBar, QMessageBox, QGroupBox, QFormLayout,
    QHeaderView, QSizePolicy, QFrame, QGraphicsTextItem
)
from PyQt5.QtCore import Qt, QRectF, QPointF
from PyQt5.QtGui import QColor, QPen, QBrush, QFont, QPainter


# ============================================================================
# DATA MODELS
# ============================================================================

class ZoneType(Enum):
    """Types of terrain zones on the map."""
    FOREST = "forest"
    COAST = "coast"
    MOUNTAINS = "mountains"
    PLAIN = "plain"
    CITY = "city"


class Season(Enum):
    """Seasons affecting weather generation."""
    SPRING = "spring"
    SUMMER = "summer"
    AUTUMN = "autumn"
    WINTER = "winter"


@dataclass
class Weather:
    """Represents weather conditions for a zone or region."""
    temperature: int = 20  # -10 to 40
    precipitation: int = 30  # 0 to 100 mm
    wind_speed: int = 10  # 0 to 30 m/s
    cloudiness: int = 50  # 0 to 100%

    def clamp(self):
        """Clamp all values to their valid ranges."""
        self.temperature = max(-10, min(40, self.temperature))
        self.precipitation = max(0, min(100, self.precipitation))
        self.wind_speed = max(0, min(30, self.wind_speed))
        self.cloudiness = max(0, min(100, self.cloudiness))

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> 'Weather':
        return cls(**data)


@dataclass
class Zone:
    """Represents a single zone on the map."""
    x: int
    y: int
    zone_type: ZoneType
    weather: Weather = field(default_factory=Weather)

    def get_color(self) -> QColor:
        """Return color based on zone type."""
        colors = {
            ZoneType.FOREST: QColor(34, 139, 34),      # Forest green
            ZoneType.COAST: QColor(0, 191, 255),       # Deep sky blue
            ZoneType.MOUNTAINS: QColor(128, 128, 128), # Gray
            ZoneType.PLAIN: QColor(255, 255, 0),       # Yellow
            ZoneType.CITY: QColor(255, 165, 0),        # Orange
        }
        return colors.get(self.zone_type, QColor(200, 200, 200))


@dataclass
class EconomicAgent:
    """Represents an economic agent tied to a zone type."""
    name: str
    zone_type: ZoneType
    base_payment: int
    base_penalty: int

    def calculate_payment(self, forecast: Weather, actual: Weather) -> int:
        """
        Calculate payment or penalty based on forecast accuracy.
        Returns positive for payment, negative for penalty.
        """
        raise NotImplementedError


class FarmerAgent(EconomicAgent):
    """Farmer in Plain zones - cares about precipitation."""
    def __init__(self):
        super().__init__("Farmer", ZoneType.PLAIN, 100, 50)

    def calculate_payment(self, forecast: Weather, actual: Weather) -> int:
        if abs(actual.precipitation - forecast.precipitation) <= forecast.precipitation * 0.2 + 1:
            error = abs(actual.precipitation - forecast.precipitation) / max(forecast.precipitation, 1)
            return int(self.base_payment * (1 - error))
        
        # Severe drought or flood
        if actual.precipitation < 10 or actual.precipitation > 80:
            return -self.base_penalty
        
        # High error penalty
        error = abs(actual.precipitation - forecast.precipitation) / 100
        if error > 0.7:
            return -int(self.base_payment * 0.5)
        return int(self.base_payment * (1 - error))


class EnergyAgent(EconomicAgent):
    """Energy company in City zones - cares about wind and temperature."""
    def __init__(self):
        super().__init__("Energy Company", ZoneType.CITY, 80, 40)

    def calculate_payment(self, forecast: Weather, actual: Weather) -> int:
        temp_error = abs(actual.temperature - forecast.temperature)
        wind_error = abs(actual.wind_speed - forecast.wind_speed)
        
        if temp_error < 3 and wind_error < 5:
            error = (temp_error / 3 + wind_error / 5) / 2
            return int(self.base_payment * (1 - error))
        
        # Penalty for high wind with rain
        if actual.wind_speed > 20 and actual.precipitation > 20:
            return -self.base_penalty
        
        error = (temp_error / 50 + wind_error / 30) / 2
        if error > 0.7:
            return -int(self.base_payment * 0.5)
        return int(self.base_payment * (1 - error))


class TourismAgent(EconomicAgent):
    """Tourism business in Coast zones - cares about cloudiness and temperature."""
    def __init__(self):
        super().__init__("Tourism", ZoneType.COAST, 60, 30)

    def calculate_payment(self, forecast: Weather, actual: Weather) -> int:
        if actual.cloudiness < 30 and actual.temperature > 20:
            error = (actual.cloudiness / 30 + max(0, 20 - actual.temperature) / 20) / 2
            return int(self.base_payment * (1 - error))
        
        # Penalty for rain
        if actual.precipitation > 20:
            return -self.base_penalty
        
        error = (actual.cloudiness / 100 + max(0, 20 - actual.temperature) / 40) / 2
        if error > 0.7:
            return -int(self.base_payment * 0.5)
        return int(self.base_payment * (1 - error))


class ForestryAgent(EconomicAgent):
    """Forestry in Forest zones - cares about wind and fire risk."""
    def __init__(self):
        super().__init__("Forestry", ZoneType.FOREST, 50, 25)

    def calculate_payment(self, forecast: Weather, actual: Weather) -> int:
        if actual.wind_speed < 15:
            error = actual.wind_speed / 15
            return int(self.base_payment * (1 - error))
        
        # Fire risk penalty
        if actual.temperature > 28 and actual.precipitation < 10:
            return -self.base_penalty
        
        error = actual.wind_speed / 30
        if error > 0.7:
            return -int(self.base_payment * 0.5)
        return int(self.base_payment * (1 - error))


class AlpinistAgent(EconomicAgent):
    """Alpinists in Mountain zones - care about visibility and storms."""
    def __init__(self):
        super().__init__("Alpinists", ZoneType.MOUNTAINS, 70, 35)

    def calculate_payment(self, forecast: Weather, actual: Weather) -> int:
        if actual.cloudiness < 40 and actual.wind_speed < 10:
            error = (actual.cloudiness / 40 + actual.wind_speed / 10) / 2
            return int(self.base_payment * (1 - error))
        
        # Blizzard penalty
        if actual.precipitation > 50 and actual.temperature < 0:
            return -self.base_penalty
        
        error = (actual.cloudiness / 100 + actual.wind_speed / 30) / 2
        if error > 0.7:
            return -int(self.base_payment * 0.5)
        return int(self.base_payment * (1 - error))


# Agent registry
AGENT_CLASSES = {
    ZoneType.PLAIN: FarmerAgent,
    ZoneType.CITY: EnergyAgent,
    ZoneType.COAST: TourismAgent,
    ZoneType.FOREST: ForestryAgent,
    ZoneType.MOUNTAINS: AlpinistAgent,
}


@dataclass
class GameState:
    """Main game state container."""
    day: int = 1
    balance: int = 500
    energy: int = 100
    eco_footprint: int = 0
    season: Season = Season.SPRING
    days_without_intervention: int = 0
    forecast: Weather = field(default_factory=Weather)
    zones: List[Zone] = field(default_factory=list)
    history: List[dict] = field(default_factory=list)
    game_over: bool = False

    def to_dict(self) -> dict:
        data = asdict(self)
        data['season'] = self.season.value
        data['forecast'] = self.forecast.to_dict()
        data['zones'] = [
            {**asdict(z), 'zone_type': z.zone_type.value, 'weather': z.weather.to_dict()}
            for z in self.zones
        ]
        return data

    @classmethod
    def from_dict(cls, data: dict) -> 'GameState':
        state = cls()
        state.day = data['day']
        state.balance = data['balance']
        state.energy = data['energy']
        state.eco_footprint = data['eco_footprint']
        state.season = Season(data['season'])
        state.days_without_intervention = data['days_without_intervention']
        state.forecast = Weather.from_dict(data['forecast'])
        state.zones = [
            Zone(
                x=z['x'], y=z['y'],
                zone_type=ZoneType(z['zone_type']),
                weather=Weather.from_dict(z['weather'])
            )
            for z in data['zones']
        ]
        state.history = data['history']
        state.game_over = data.get('game_over', False)
        return state


# ============================================================================
# GAME ENGINE
# ============================================================================

class GameEngine:
    """Core game logic and mechanics."""

    def __init__(self):
        self.state = GameState()
        self._initialize_map()

    def _initialize_map(self):
        """Create 5x5 map with different zone types."""
        self.state.zones = []
        zone_pattern = [
            [ZoneType.FOREST, ZoneType.MOUNTAINS, ZoneType.MOUNTAINS, ZoneType.FOREST, ZoneType.COAST],
            [ZoneType.FOREST, ZoneType.MOUNTAINS, ZoneType.PLAIN, ZoneType.COAST, ZoneType.COAST],
            [ZoneType.PLAIN, ZoneType.PLAIN, ZoneType.CITY, ZoneType.COAST, ZoneType.COAST],
            [ZoneType.PLAIN, ZoneType.CITY, ZoneType.CITY, ZoneType.FOREST, ZoneType.FOREST],
            [ZoneType.FOREST, ZoneType.FOREST, ZoneType.PLAIN, ZoneType.PLAIN, ZoneType.MOUNTAINS],
        ]
        
        for y in range(5):
            for x in range(5):
                zone = Zone(
                    x=x, y=y,
                    zone_type=zone_pattern[y][x],
                    weather=Weather()
                )
                self.state.zones.append(zone)

    def _get_season_offset(self) -> Tuple[int, int, int, int]:
        """Get weather offsets based on current season."""
        offsets = {
            Season.SPRING: (15, 40, 12, 50),
            Season.SUMMER: (28, 20, 8, 30),
            Season.AUTUMN: (12, 50, 15, 60),
            Season.WINTER: (-2, 60, 18, 70),
        }
        return offsets.get(self.state.season, (15, 40, 12, 50))

    def generate_real_weather(self, forecast: Weather) -> None:
        """Generate actual weather based on forecast with seasonal noise."""
        temp_off, precip_off, wind_off, cloud_off = self._get_season_offset()
        
        for zone in self.state.zones:
            # Base weather from forecast with small random deviation
            noise_temp = random.randint(-5, 5)
            noise_precip = random.randint(-15, 15)
            noise_wind = random.randint(-4, 4)
            noise_cloud = random.randint(-20, 20)
            
            zone.weather.temperature = forecast.temperature + noise_temp + (temp_off - 20) // 2
            zone.weather.precipitation = forecast.precipitation + noise_precip + (precip_off - 40) // 2
            zone.weather.wind_speed = forecast.wind_speed + noise_wind + (wind_off - 12) // 2
            zone.weather.cloudiness = forecast.cloudiness + noise_cloud + (cloud_off - 50) // 2
            
            # Add zone-specific variation
            if zone.zone_type == ZoneType.MOUNTAINS:
                zone.weather.temperature -= 5
                zone.weather.wind_speed += 3
            elif zone.zone_type == ZoneType.COAST:
                zone.weather.wind_speed += 2
                zone.weather.cloudiness += 10
            elif zone.zone_type == ZoneType.FOREST:
                zone.weather.precipitation += 5
            
            zone.weather.clamp()

    def calculate_income(self, anomaly_active: bool = False) -> int:
        """Calculate total income from all economic agents."""
        total_income = 0
        
        for zone in self.state.zones:
            agent_class = AGENT_CLASSES.get(zone.zone_type)
            if agent_class:
                agent = agent_class()
                income = agent.calculate_payment(self.state.forecast, zone.weather)
                
                # Apply eco-footprint penalty if anomaly occurred
                if anomaly_active:
                    income = income // 2
                
                total_income += income
        
        return total_income

    def apply_intervention(self, intervention_type: str) -> Tuple[bool, str]:
        """
        Apply an intervention to the forecast.
        Returns (success, message).
        """
        costs = {
            "rain": 20,
            "clear": 25,
            "warm": 15,
            "wind": 10,
        }
        
        cost = costs.get(intervention_type, 0)
        if self.state.energy < cost:
            return False, "Not enough energy!"
        
        self.state.energy -= cost
        self.state.eco_footprint += 5
        self.state.days_without_intervention = 0
        
        if intervention_type == "rain":
            self.state.forecast.precipitation = min(100, self.state.forecast.precipitation + 30)
            return True, "Rain called (+30 precipitation)"
        elif intervention_type == "clear":
            self.state.forecast.cloudiness = max(0, self.state.forecast.cloudiness - 40)
            return True, "Clouds dispersed (-40 cloudiness)"
        elif intervention_type == "warm":
            self.state.forecast.temperature = min(40, self.state.forecast.temperature + 5)
            return True, "Warming applied (+5°C)"
        elif intervention_type == "wind":
            self.state.forecast.wind_speed = min(30, self.state.forecast.wind_speed + 10)
            return True, "Wind strengthened (+10 m/s)"
        
        return False, "Unknown intervention"

    def advance_day(self, forecast_input: Weather) -> Tuple[int, str]:
        """
        Advance to the next day with the given forecast.
        Returns (income, event_message).
        """
        self.state.forecast = forecast_input
        self.state.forecast.clamp()
        
        # Check for climate anomaly FIRST (before generating weather)
        event_message = ""
        anomaly_occurred = False
        if self.state.eco_footprint >= 200:
            anomalies = ["Hurricane", "Flood", "Drought"]
            anomaly = random.choice(anomalies)
            event_message = f"CLIMATE ANOMALY: {anomaly}! Income reduced by 50%."
            self.state.eco_footprint = 0
            anomaly_occurred = True
        
        # Generate real weather
        self.generate_real_weather(self.state.forecast)
        
        # Calculate income (with anomaly penalty if applicable)
        income = self.calculate_income(anomaly_occurred)
        
        # Update balance
        self.state.balance += income
        self.state.day += 1
        
        # Restore energy
        self.state.energy = min(100, self.state.energy + 10)
        
        # Reduce eco footprint if no interventions for 10+ days
        if self.state.days_without_intervention >= 10:
            self.state.eco_footprint = max(0, self.state.eco_footprint - 10)
            if self.state.eco_footprint == 0 and event_message:
                event_message += " Eco footprint reduced naturally."
            elif self.state.eco_footprint == 0:
                event_message = "Eco footprint reduced naturally."
        else:
            self.state.days_without_intervention += 1
        
        # Update season every 7 days
        season_index = ((self.state.day - 1) // 7) % 4
        self.state.season = list(Season)[season_index]
        
        # Record history
        avg_temp = sum(z.weather.temperature for z in self.state.zones) // len(self.state.zones)
        avg_precip = sum(z.weather.precipitation for z in self.state.zones) // len(self.state.zones)
        avg_wind = sum(z.weather.wind_speed for z in self.state.zones) // len(self.state.zones)
        
        self.state.history.append({
            'day': self.state.day - 1,
            'forecast': f"{self.state.forecast.temperature}°C / {self.state.forecast.precipitation}mm / {self.state.forecast.wind_speed}m/s",
            'actual': f"{avg_temp}°C / {avg_precip}mm / {avg_wind}m/s",
            'income': income,
            'eco_footprint': self.state.eco_footprint,
        })
        
        # Check game over
        if self.state.balance < 0:
            self.state.game_over = True
            event_message += " BANKRUPTCY! Game Over."
        
        return income, event_message

    def save_game(self, filepath: str) -> bool:
        """Save game state to JSON file."""
        try:
            with open(filepath, 'w') as f:
                json.dump(self.state.to_dict(), f, indent=2)
            return True
        except Exception:
            return False

    def load_game(self, filepath: str) -> bool:
        """Load game state from JSON file."""
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
            self.state = GameState.from_dict(data)
            return True
        except Exception:
            return False


# ============================================================================
# GRAPHICAL INTERFACE
# ============================================================================

class MapGraphicsItem(QGraphicsRectItem):
    """Graphics item representing a zone on the map."""
    
    def __init__(self, zone: Zone, cell_size: int = 80):
        super().__init__(0, 0, cell_size, cell_size)
        self.zone = zone
        self.setPen(QPen(QColor(50, 50, 50), 2))
        self.setBrush(QBrush(zone.get_color()))
        self.setAcceptHoverEvents(True)
        
        # Add zone type label
        self.label = QGraphicsTextItem(zone.zone_type.value[:4].upper(), self)
        self.label.setDefaultTextColor(QColor(255, 255, 255))
        self.label.setFont(QFont("Arial", 10, QFont.Bold))
        self.label.setPos(5, 30)

    def hoverEnterEvent(self, event):
        self.setBrush(QBrush(self.zone.get_color().lighter(120)))
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self.setBrush(QBrush(self.zone.get_color()))
        super().hoverLeaveEvent(event)


class MapView(QGraphicsView):
    """Graphics view for the 5x5 map."""
    
    zone_selected = object  # Signal emitted when a zone is clicked
    
    def __init__(self, game_engine: GameEngine):
        super().__init__()
        self.game_engine = game_engine
        self.cell_size = 80
        
        self.setScene(QGraphicsScene())
        self.setRenderHint(QPainter.Antialiasing)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFixedSize(self.cell_size * 5 + 10, self.cell_size * 5 + 10)
        
        self._render_map()

    def _render_map(self):
        """Render all zones on the map."""
        self.scene().clear()
        
        for zone in self.game_engine.state.zones:
            item = MapGraphicsItem(zone, self.cell_size)
            item.setPos(zone.x * self.cell_size, zone.y * self.cell_size)
            item.data = zone  # Store zone reference
            self.scene().addItem(item)

    def mousePressEvent(self, event):
        """Handle click on map zone."""
        scene_pos = self.mapToScene(event.pos())
        items = self.scene().items(scene_pos)
        
        for item in items:
            if isinstance(item, MapGraphicsItem):
                self.zone_selected.emit(item.zone)
                break
        
        super().mousePressEvent(event)


class ZoneInfoPanel(QWidget):
    """Panel displaying information about selected zone."""
    
    def __init__(self):
        super().__init__()
        self.setMinimumWidth(250)
        self.setMaximumWidth(300)
        
        layout = QVBoxLayout()
        
        self.title = QLabel("Zone Information")
        self.title.setFont(QFont("Arial", 14, QFont.Bold))
        layout.addWidget(self.title)
        
        self.info_form = QFormLayout()
        self.zone_type_label = QLabel("-")
        self.temp_label = QLabel("-")
        self.precip_label = QLabel("-")
        self.wind_label = QLabel("-")
        self.cloud_label = QLabel("-")
        self.agents_label = QLabel("-")
        
        self.info_form.addRow("Type:", self.zone_type_label)
        self.info_form.addRow("Temperature:", self.temp_label)
        self.info_form.addRow("Precipitation:", self.precip_label)
        self.info_form.addRow("Wind Speed:", self.wind_label)
        self.info_form.addRow("Cloudiness:", self.cloud_label)
        self.info_form.addRow("Agents:", self.agents_label)
        
        layout.addLayout(self.info_form)
        layout.addStretch()
        self.setLayout(layout)

    def update_zone(self, zone: Optional[Zone]):
        """Update panel with zone information."""
        if not zone:
            self.zone_type_label.setText("-")
            self.temp_label.setText("-")
            self.precip_label.setText("-")
            self.wind_label.setText("-")
            self.cloud_label.setText("-")
            self.agents_label.setText("-")
            return
        
        self.zone_type_label.setText(zone.zone_type.value.capitalize())
        self.temp_label.setText(f"{zone.weather.temperature}°C")
        self.precip_label.setText(f"{zone.weather.precipitation} mm")
        self.wind_label.setText(f"{zone.weather.wind_speed} m/s")
        self.cloud_label.setText(f"{zone.weather.cloudiness}%")
        
        agent_name = AGENT_CLASSES.get(zone.zone_type, lambda: None)
        if agent_name:
            agent = agent_name()
            self.agents_label.setText(agent.name)
        else:
            self.agents_label.setText("None")


class ForecastTab(QWidget):
    """Tab for making weather forecasts."""
    
    def __init__(self, game_engine: GameEngine):
        super().__init__()
        self.game_engine = game_engine
        
        layout = QVBoxLayout()
        
        # Forecast input group
        forecast_group = QGroupBox("Make Forecast for Tomorrow")
        forecast_layout = QFormLayout()
        
        self.temp_spin = QSpinBox()
        self.temp_spin.setRange(-10, 40)
        self.temp_spin.setValue(20)
        
        self.precip_spin = QSpinBox()
        self.precip_spin.setRange(0, 100)
        self.precip_spin.setValue(30)
        
        self.wind_spin = QSpinBox()
        self.wind_spin.setRange(0, 30)
        self.wind_spin.setValue(10)
        
        forecast_layout.addRow("Temperature (°C):", self.temp_spin)
        forecast_layout.addRow("Precipitation (mm):", self.precip_spin)
        forecast_layout.addRow("Wind Speed (m/s):", self.wind_spin)
        
        forecast_group.setLayout(forecast_layout)
        layout.addWidget(forecast_group)
        
        # Stats group
        stats_group = QGroupBox("Current Status")
        stats_layout = QFormLayout()
        
        self.balance_label = QLabel("500")
        self.balance_label.setFont(QFont("Arial", 12, QFont.Bold))
        
        self.energy_bar = QProgressBar()
        self.energy_bar.setRange(0, 100)
        self.energy_bar.setValue(100)
        
        self.eco_label = QLabel("0")
        self.season_label = QLabel("Spring")
        self.day_label = QLabel("1")
        
        stats_layout.addRow("Balance:", self.balance_label)
        stats_layout.addRow("Energy:", self.energy_bar)
        stats_layout.addRow("Eco Footprint:", self.eco_label)
        stats_layout.addRow("Season:", self.season_label)
        stats_layout.addRow("Day:", self.day_label)
        
        stats_group.setLayout(stats_layout)
        layout.addWidget(stats_group)
        
        # Submit button
        self.submit_btn = QPushButton("Submit Forecast & Next Day")
        self.submit_btn.setMinimumHeight(50)
        self.submit_btn.setFont(QFont("Arial", 12, QFont.Bold))
        layout.addWidget(self.submit_btn)
        
        layout.addStretch()
        self.setLayout(layout)

    def update_display(self):
        """Update display with current game state."""
        state = self.game_engine.state
        self.balance_label.setText(str(state.balance))
        self.energy_bar.setValue(state.energy)
        self.eco_label.setText(str(state.eco_footprint))
        self.season_label.setText(state.season.value.capitalize())
        self.day_label.setText(str(state.day))
        
        # Pre-fill with current forecast
        self.temp_spin.setValue(state.forecast.temperature)
        self.precip_spin.setValue(state.forecast.precipitation)
        self.wind_spin.setValue(state.forecast.wind_speed)


class InterventionTab(QWidget):
    """Tab for weather interventions."""
    
    def __init__(self, game_engine: GameEngine):
        super().__init__()
        self.game_engine = game_engine
        
        layout = QVBoxLayout()
        
        info_label = QLabel("Apply interventions BEFORE submitting forecast.\nEach intervention increases eco footprint by 5.")
        info_label.setWordWrap(True)
        layout.addWidget(info_label)
        
        # Intervention cards
        self.interventions = {
            "rain": {"name": "Call Rain", "effect": "+30 precip", "cost": 20},
            "clear": {"name": "Clear Skies", "effect": "-40 clouds", "cost": 25},
            "warm": {"name": "Warmth", "effect": "+5°C", "cost": 15},
            "wind": {"name": "Strong Wind", "effect": "+10 m/s", "cost": 10},
        }
        
        self.buttons = {}
        for key, data in self.interventions.items():
            btn = QPushButton(f"{data['name']}\n{data['effect']}\nCost: {data['cost']} energy")
            btn.setMinimumHeight(80)
            btn.clicked.connect(lambda checked, k=key: self._apply_intervention(k))
            self.buttons[key] = btn
            layout.addWidget(btn)
        
        layout.addStretch()
        self.setLayout(layout)

    def _apply_intervention(self, intervention_type: str):
        """Handle intervention button click."""
        success, message = self.game_engine.apply_intervention(intervention_type)
        
        # Emit signal or update UI
        parent = self.parentWidget()
        while parent:
            if hasattr(parent, 'statusBar'):
                parent.statusBar().showMessage(message, 5000)
                break
            parent = parent.parentWidget()
        
        # Update buttons state
        self.update_buttons()

    def update_buttons(self):
        """Update button states based on available energy."""
        energy = self.game_engine.state.energy
        for key, data in self.interventions.items():
            self.buttons[key].setEnabled(energy >= data['cost'])


class HistoryTab(QWidget):
    """Tab showing game history."""
    
    def __init__(self, game_engine: GameEngine):
        super().__init__()
        self.game_engine = game_engine
        
        layout = QVBoxLayout()
        
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Day", "Forecast", "Actual Weather", "Income", "Eco Footprint"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        
        layout.addWidget(self.table)
        self.setLayout(layout)

    def update_history(self):
        """Update table with game history."""
        self.table.setRowCount(len(self.game_engine.state.history))
        
        for row, record in enumerate(self.game_engine.state.history):
            self.table.setItem(row, 0, QTableWidgetItem(str(record['day'])))
            self.table.setItem(row, 1, QTableWidgetItem(record['forecast']))
            self.table.setItem(row, 2, QTableWidgetItem(record['actual']))
            
            income_item = QTableWidgetItem(str(record['income']))
            income_item.setForeground(Qt.green if record['income'] >= 0 else Qt.red)
            self.table.setItem(row, 3, income_item)
            
            self.table.setItem(row, 4, QTableWidgetItem(str(record['eco_footprint'])))


class StartWindow(QMainWindow):
    """Start screen window."""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Weather Bureau - Start")
        self.setMinimumSize(400, 300)
        
        central = QWidget()
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignCenter)
        
        title = QLabel("🌤️ Weather Bureau 🌤️")
        title.setFont(QFont("Arial", 24, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        subtitle = QLabel("Predict weather, manage interventions, balance economy and ecology!")
        subtitle.setWordWrap(True)
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitle)
        
        layout.addSpacing(30)
        
        self.new_game_btn = QPushButton("🎮 New Game")
        self.new_game_btn.setMinimumHeight(50)
        self.new_game_btn.setFont(QFont("Arial", 14))
        self.new_game_btn.clicked.connect(self._start_new_game)
        layout.addWidget(self.new_game_btn)
        
        self.load_game_btn = QPushButton("📂 Load Game")
        self.load_game_btn.setMinimumHeight(50)
        self.load_game_btn.setFont(QFont("Arial", 14))
        self.load_game_btn.clicked.connect(self._load_game)
        layout.addWidget(self.load_game_btn)
        
        layout.addSpacing(20)
        
        exit_btn = QPushButton("❌ Exit")
        exit_btn.clicked.connect(self.close)
        layout.addWidget(exit_btn)
        
        central.setLayout(layout)
        self.setCentralWidget(central)

    def _start_new_game(self):
        """Start new game."""
        self.game_window = GameWindow()
        self.game_window.show()
        self.close()

    def _load_game(self):
        """Load saved game."""
        from PyQt5.QtWidgets import QFileDialog
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Load Game", "", "JSON Files (*.json)"
        )
        
        if filepath:
            self.game_window = GameWindow(load_path=filepath)
            if self.game_window.game_engine.state.game_over:
                QMessageBox.warning(self, "Game Over", "This saved game has ended. Starting new game instead.")
                self.game_window = GameWindow()
            self.game_window.show()
            self.close()


class GameWindow(QMainWindow):
    """Main game window."""
    
    def __init__(self, load_path: Optional[str] = None):
        super().__init__()
        self.setWindowTitle("Weather Bureau")
        self.setMinimumSize(1200, 800)
        
        self.game_engine = GameEngine()
        
        if load_path:
            if not self.game_engine.load_game(load_path):
                QMessageBox.critical(self, "Error", "Failed to load game file.")
        
        self._setup_ui()
        self._connect_signals()
        self._update_all()

    def _setup_ui(self):
        """Setup user interface."""
        central = QWidget()
        main_layout = QHBoxLayout()
        
        # Left side: Tabs
        tabs = QTabWidget()
        
        # Map tab
        map_widget = QWidget()
        map_layout = QHBoxLayout()
        self.map_view = MapView(self.game_engine)
        self.zone_panel = ZoneInfoPanel()
        map_layout.addWidget(self.map_view)
        map_layout.addWidget(self.zone_panel)
        map_widget.setLayout(map_layout)
        tabs.addTab(map_widget, "🗺️ Map")
        
        # Forecast tab
        self.forecast_tab = ForecastTab(self.game_engine)
        tabs.addTab(self.forecast_tab, "📊 Forecast")
        
        # Intervention tab
        self.intervention_tab = InterventionTab(self.game_engine)
        tabs.addTab(self.intervention_tab, "⚡ Interventions")
        
        # History tab
        self.history_tab = HistoryTab(self.game_engine)
        tabs.addTab(self.history_tab, "📜 History")
        
        main_layout.addWidget(tabs, stretch=3)
        
        # Right side: Quick actions
        quick_panel = QWidget()
        quick_layout = QVBoxLayout()
        quick_layout.setAlignment(Qt.AlignTop)
        
        save_btn = QPushButton("💾 Save Game")
        save_btn.clicked.connect(self._save_game)
        quick_layout.addWidget(save_btn)
        
        restart_btn = QPushButton("🔄 Restart")
        restart_btn.clicked.connect(self._restart_game)
        quick_layout.addWidget(restart_btn)
        
        help_btn = QPushButton("❓ Help")
        help_btn.clicked.connect(self._show_help)
        quick_layout.addWidget(help_btn)
        
        quick_layout.addStretch()
        quick_panel.setLayout(quick_layout)
        main_layout.addWidget(quick_panel, stretch=1)
        
        central.setLayout(main_layout)
        self.setCentralWidget(central)
        
        # Status bar
        self.statusBar().showMessage("Welcome to Weather Bureau! Make your first forecast.", 5000)

    def _connect_signals(self):
        """Connect signals and slots."""
        self.map_view.zone_selected.connect(self.zone_panel.update_zone)
        self.forecast_tab.submit_btn.clicked.connect(self._submit_forecast)
        self.intervention_tab.update_buttons()

    def _update_all(self):
        """Update all UI components."""
        self.map_view._render_map()
        self.forecast_tab.update_display()
        self.history_tab.update_history()
        self.intervention_tab.update_buttons()

    def _submit_forecast(self):
        """Handle forecast submission."""
        if self.game_engine.state.game_over:
            QMessageBox.information(self, "Game Over", "Game has ended. Please restart.")
            return
        
        forecast = Weather(
            temperature=self.forecast_tab.temp_spin.value(),
            precipitation=self.forecast_tab.precip_spin.value(),
            wind_speed=self.forecast_tab.wind_spin.value(),
            cloudiness=50  # Default, could be added to input
        )
        
        income, event = self.game_engine.advance_day(forecast)
        
        self._update_all()
        
        status_msg = f"Day {self.game_engine.state.day - 1}: Income = {income}"
        if event:
            status_msg += f". {event}"
        self.statusBar().showMessage(status_msg, 10000)
        
        if self.game_engine.state.game_over:
            QMessageBox.critical(
                self, "Game Over",
                f"Bankruptcy! Final score: {self.game_engine.state.day - 1} days.\n"
                f"Final balance: {self.game_engine.state.balance}"
            )

    def _save_game(self):
        """Save game to file."""
        from PyQt5.QtWidgets import QFileDialog
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Save Game", "weather_bureau_save.json", "JSON Files (*.json)"
        )
        
        if filepath:
            if self.game_engine.save_game(filepath):
                self.statusBar().showMessage("Game saved successfully!", 3000)
            else:
                QMessageBox.critical(self, "Error", "Failed to save game.")

    def _restart_game(self):
        """Restart game."""
        reply = QMessageBox.question(
            self, "Restart", "Are you sure you want to restart?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.game_engine = GameEngine()
            self._update_all()
            self.statusBar().showMessage("New game started!", 3000)

    def _show_help(self):
        """Show help dialog."""
        help_text = """
        <h2>Weather Bureau - Help</h2>
        <p><b>Goal:</b> Earn money by making accurate weather forecasts.</p>
        
        <p><b>How to play:</b></p>
        <ol>
        <li>Go to <b>Forecast</b> tab and set temperature, precipitation, and wind.</li>
        <li>Optionally use <b>Interventions</b> to modify weather (costs energy).</li>
        <li>Click "Submit Forecast & Next Day" to advance.</li>
        <li>Check <b>Map</b> to see zone details and current weather.</li>
        <li>Monitor <b>History</b> for past performance.</li>
        </ol>
        
        <p><b>Tips:</b></p>
        <ul>
        <li>Accurate forecasts earn more money.</li>
        <li>Interventions increase eco footprint - too much causes disasters!</li>
        <li>Different zones have different economic agents with unique requirements.</li>
        <li>Seasons change every 7 days, affecting weather patterns.</li>
        </ul>
        """
        
        QMessageBox.information(self, "Help", help_text)

    def closeEvent(self, event):
        """Handle window close event."""
        if not self.game_engine.state.game_over:
            reply = QMessageBox.question(
                self, "Exit",
                "Do you want to save before exiting?",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel
            )
            
            if reply == QMessageBox.Save:
                self._save_game()
                event.accept()
            elif reply == QMessageBox.Discard:
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

def main():
    """Main entry point for the application."""
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # Set application-wide font
    font = QFont("Arial", 10)
    app.setFont(font)
    
    # Show start window
    start_window = StartWindow()
    start_window.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
