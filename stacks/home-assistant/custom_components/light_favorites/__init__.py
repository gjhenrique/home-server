"""Read the favorite colors saved in a light's Home Assistant color picker."""

import voluptuous as vol

from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.typing import ConfigType

DOMAIN = "light_favorites"
CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register a response-only action; do not cache the palette."""
    registry = er.async_get(hass)

    async def get_colors(call: ServiceCall) -> ServiceResponse:
        entity_id = call.data[ATTR_ENTITY_ID]
        if (user_id := call.context.user_id) is not None:
            user = await hass.auth.async_get_user(user_id)
            if user is None or not user.permissions.check_entity(entity_id, POLICY_READ):
                raise Unauthorized(context=call.context, entity_id=entity_id)

        entry = registry.async_get(entity_id)
        options = entry.options.get("light", {}) if entry else {}
        return {"colors": [dict(color) for color in options.get("favorite_colors", [])]}

    hass.services.async_register(
        DOMAIN,
        "get",
        get_colors,
        schema=vol.Schema({vol.Required(ATTR_ENTITY_ID): cv.entity_domain("light")}),
        supports_response=SupportsResponse.ONLY,
    )
    return True
