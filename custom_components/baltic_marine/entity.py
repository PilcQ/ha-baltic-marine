"""Base entity for Baltic Marine."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from .const import ATTRIBUTION, DOMAIN, MANUFACTURER


class BalticMarineEntity[C: DataUpdateCoordinator](CoordinatorEntity[C]):
    """Common entity attributes. All entities of a location share one device."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    @property
    def available(self) -> bool:
        """Unavailable also until the source has answered for the first time."""
        return super().available and self.coordinator.data is not None

    def __init__(self, coordinator: C, key: str) -> None:
        """Initialise."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model="Marine Hub",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://github.com/PilcQ/ha-baltic-marine",
        )
