from homeassistant import config_entries

from .const import DOMAIN


class ParowanieConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None or True:
            return self.async_create_entry(title="Parowanie Bluetooth", data={})
