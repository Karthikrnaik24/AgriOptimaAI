"""Five-zone agricultural domain physics and synthetic educational scenario presets."""

from copy import deepcopy

import numpy as np

from app.schemas.farm import FarmScenario, ObjectiveWeights, ScenarioPresetId, ZoneConfig

SYNTHETIC_DATA_DISCLAIMER = (
    "Synthetic educational simulation data created for Nature-Inspired Computation "
    "benchmarking; values do not represent real farm sensor measurements."
)


class AgriculturalDomain:
    """Vectorized physical model for the five-zone smart irrigation problem."""

    def __init__(self, scenario: FarmScenario) -> None:
        self.scenario = scenario
        self.num_zones = len(scenario.zones)
        if self.num_zones != 5:
            raise ValueError(f"Expected exactly 5 agricultural zones, got {self.num_zones}.")

        self.zone_names = [z.name for z in scenario.zones]
        self.crop_names = [z.crop_name for z in scenario.zones]

        self.area_m2 = np.array([z.area_m2 for z in scenario.zones], dtype=np.float64)
        self.initial_moisture_pct = np.array(
            [z.initial_moisture_pct for z in scenario.zones], dtype=np.float64
        )
        self.target_moisture_pct = np.array(
            [z.target_moisture_pct for z in scenario.zones], dtype=np.float64
        )
        self.lower_moisture_pct = np.array(
            [z.lower_moisture_pct for z in scenario.zones], dtype=np.float64
        )
        self.upper_moisture_pct = np.array(
            [z.upper_moisture_pct for z in scenario.zones], dtype=np.float64
        )
        self.root_depth_mm = np.array([z.root_depth_mm for z in scenario.zones], dtype=np.float64)
        self.evapotranspiration_mm = np.array(
            [z.evapotranspiration_mm for z in scenario.zones], dtype=np.float64
        )
        self.irrigation_efficiency = np.array(
            [z.irrigation_efficiency for z in scenario.zones], dtype=np.float64
        )
        self.min_irrigation_mm = np.array(
            [z.min_irrigation_mm for z in scenario.zones], dtype=np.float64
        )
        self.max_irrigation_mm = np.array(
            [z.max_irrigation_mm for z in scenario.zones], dtype=np.float64
        )
        self.sensitivity_weights = np.array(
            [z.sensitivity_weight for z in scenario.zones], dtype=np.float64
        )

        self.reservoir_capacity_m3 = float(scenario.reservoir_capacity_m3)
        self.comfort_half_band_pct = (self.upper_moisture_pct - self.lower_moisture_pct) / 2.0
        self.irrigation_span_mm = np.maximum(self.max_irrigation_mm - self.min_irrigation_mm, 1e-9)

    def compute_final_moisture(self, irrigation_mm: np.ndarray) -> np.ndarray:
        """Compute post-irrigation volumetric soil moisture (%) for each zone.

        Equation:
            theta_final = theta_initial + 100 * (efficiency * irrigation - evapotranspiration) / root_depth
        """
        x = np.asarray(irrigation_mm, dtype=np.float64)
        net_water_mm = self.irrigation_efficiency * x - self.evapotranspiration_mm
        return self.initial_moisture_pct + 100.0 * (net_water_mm / self.root_depth_mm)

    def compute_zone_water_m3(self, irrigation_mm: np.ndarray) -> np.ndarray:
        """Compute irrigation water volume in cubic metres (m^3) per zone.

        Equation:
            V_i = area_i * irrigation_depth_i / 1000
        """
        x = np.asarray(irrigation_mm, dtype=np.float64)
        return (self.area_m2 * x) / 1000.0

    def compute_total_water_m3(self, irrigation_mm: np.ndarray) -> float:
        """Compute total irrigation water consumed across all five zones (m^3)."""
        return float(np.sum(self.compute_zone_water_m3(irrigation_mm)))

    def compute_target_irrigation_depths(self) -> np.ndarray:
        """Analytical irrigation depths (mm) required to hit exact target moisture."""
        required_net_mm = (
            (self.target_moisture_pct - self.initial_moisture_pct) * self.root_depth_mm / 100.0
        ) + self.evapotranspiration_mm
        return required_net_mm / self.irrigation_efficiency


def _build_baseline_zones() -> list[ZoneConfig]:
    """Return the documented 5-zone synthetic educational dataset."""
    return [
        ZoneConfig(
            name="Zone 1",
            crop_name="Wheat",
            area_m2=1000.0,
            initial_moisture_pct=20.0,
            target_moisture_pct=26.0,
            lower_moisture_pct=24.0,
            upper_moisture_pct=28.0,
            root_depth_mm=600.0,
            evapotranspiration_mm=3.0,
            irrigation_efficiency=0.85,
            min_irrigation_mm=0.0,
            max_irrigation_mm=80.0,
            sensitivity_weight=1.0,
        ),
        ZoneConfig(
            name="Zone 2",
            crop_name="Maize",
            area_m2=1200.0,
            initial_moisture_pct=19.0,
            target_moisture_pct=27.0,
            lower_moisture_pct=24.0,
            upper_moisture_pct=30.0,
            root_depth_mm=700.0,
            evapotranspiration_mm=4.0,
            irrigation_efficiency=0.90,
            min_irrigation_mm=0.0,
            max_irrigation_mm=85.0,
            sensitivity_weight=1.1,
        ),
        ZoneConfig(
            name="Zone 3",
            crop_name="Tomato",
            area_m2=800.0,
            initial_moisture_pct=18.0,
            target_moisture_pct=25.0,
            lower_moisture_pct=22.0,
            upper_moisture_pct=28.0,
            root_depth_mm=500.0,
            evapotranspiration_mm=3.5,
            irrigation_efficiency=0.85,
            min_irrigation_mm=0.0,
            max_irrigation_mm=75.0,
            sensitivity_weight=1.25,
        ),
        ZoneConfig(
            name="Zone 4",
            crop_name="Soybean",
            area_m2=900.0,
            initial_moisture_pct=22.0,
            target_moisture_pct=28.0,
            lower_moisture_pct=25.0,
            upper_moisture_pct=31.0,
            root_depth_mm=650.0,
            evapotranspiration_mm=3.0,
            irrigation_efficiency=0.88,
            min_irrigation_mm=0.0,
            max_irrigation_mm=80.0,
            sensitivity_weight=1.0,
        ),
        ZoneConfig(
            name="Zone 5",
            crop_name="Citrus",
            area_m2=1500.0,
            initial_moisture_pct=20.0,
            target_moisture_pct=27.0,
            lower_moisture_pct=24.0,
            upper_moisture_pct=30.0,
            root_depth_mm=800.0,
            evapotranspiration_mm=4.0,
            irrigation_efficiency=0.90,
            min_irrigation_mm=0.0,
            max_irrigation_mm=85.0,
            sensitivity_weight=0.9,
        ),
    ]


def _build_presets() -> dict[str, FarmScenario]:
    """Build the three documented synthetic educational farm scenario presets."""
    baseline_zones = _build_baseline_zones()

    balanced = FarmScenario(
        id="balanced_farm",
        name="Balanced Farm",
        description=(
            "Baseline 5-zone educational scenario with 340 m^3 reservoir capacity. "
            "Exact target moisture requires ~305.07 m^3, allowing feasible moisture-vs-water optimization."
        ),
        data_disclaimer=SYNTHETIC_DATA_DISCLAIMER,
        is_synthetic_educational=True,
        reservoir_capacity_m3=340.0,
        target_benchmark_cost=0.20,
        zones=baseline_zones,
        objective_weights=ObjectiveWeights(),
    )

    # Drought Stress: reduce initial soil moisture by 2.5 percentage points in all 5 zones
    # (Wheat 17.5%, Maize 16.5%, Tomato 15.5%, Soybean 19.5%, Citrus 17.5%) while keeping
    # reservoir capacity at 340 m^3. Reaching all exact targets would require ~404.9 m^3 (>340 m^3),
    # whereas keeping every zone within [lower, upper] requires ~291.6 m^3 (<=340 m^3),
    # forcing algorithms to prioritize sensitive crops under water scarcity.
    drought_zones = deepcopy(baseline_zones)
    drought_initial_moistures = [17.5, 16.5, 15.5, 19.5, 17.5]
    for zone, reduced_moisture in zip(drought_zones, drought_initial_moistures):
        zone.initial_moisture_pct = reduced_moisture

    drought_stress = FarmScenario(
        id="drought_stress",
        name="Drought Stress",
        description=(
            "Synthetic drought scenario reducing initial moisture by 2.5% per zone "
            "(Wheat 17.5%, Maize 16.5%, Tomato 15.5%, Soybean 19.5%, Citrus 17.5%) under a 340 m^3 cap. "
            "Full targets exceed capacity (~404.9 m^3), testing crop-sensitivity prioritization."
        ),
        data_disclaimer=SYNTHETIC_DATA_DISCLAIMER,
        is_synthetic_educational=True,
        reservoir_capacity_m3=340.0,
        target_benchmark_cost=0.40,
        zones=drought_zones,
        objective_weights=ObjectiveWeights(),
    )

    # Strict Water Cap: baseline initial moistures, reservoir reduced from 340 m^3 to 240 m^3.
    # Full targets (~305.07 m^3) exceed the 240 m^3 cap, while meeting all lower comfort limits
    # requires ~188.89 m^3, testing constrained optimization near the reservoir boundary.
    strict_cap = FarmScenario(
        id="strict_water_cap",
        name="Strict Water Cap",
        description=(
            "Baseline soil moistures with reservoir capacity reduced from 340 m^3 to 240 m^3. "
            "Full target demand (~305.07 m^3) is infeasible, requiring optimal deficit allocation."
        ),
        data_disclaimer=SYNTHETIC_DATA_DISCLAIMER,
        is_synthetic_educational=True,
        reservoir_capacity_m3=240.0,
        target_benchmark_cost=0.45,
        zones=deepcopy(baseline_zones),
        objective_weights=ObjectiveWeights(),
    )

    return {
        "balanced_farm": balanced,
        "drought_stress": drought_stress,
        "strict_water_cap": strict_cap,
    }


SCENARIO_PRESETS: dict[str, FarmScenario] = _build_presets()


def list_scenario_presets() -> list[FarmScenario]:
    """Return deep copies of all built-in educational farm scenarios."""
    return [deepcopy(s) for s in SCENARIO_PRESETS.values()]


def get_scenario_preset(preset_id: ScenarioPresetId) -> FarmScenario:
    """Return a deep copy of a single built-in educational farm scenario."""
    if preset_id not in SCENARIO_PRESETS:
        raise KeyError(f"Unknown scenario preset: {preset_id}")
    return deepcopy(SCENARIO_PRESETS[preset_id])
