DOMAIN = "bt_parowanie"
SLOTS = 8
SCAN_INTERVAL = 5
DISCOVERY_SOURCES = {
    "bluetooth": "Bluetooth",
    "zeroconf": "Wi-Fi",
    "dhcp": "Wi-Fi",
    "ssdp": "Wi-Fi",
    "homekit": "HomeKit",
    "usb": "USB",
    "integration_discovery": "Wi-Fi",
    "mqtt": "MQTT",
}

# najczęstsi producenci (Bluetooth SIG company identifiers)
MANUFACTURERS = {
    0x004C: "Apple", 0x0075: "Samsung", 0x0006: "Microsoft", 0x00E0: "Google", 0x0157: "Huami (Amazfit/Mi Band)",
    0x038F: "Xiaomi", 0x0969: "Woan (SwitchBot)", 0xEC88: "Govee", 0x0499: "Ruuvi", 0x0059: "Nordic",
    0x02E5: "Espressif", 0x0087: "Garmin", 0x00D2: "Dialog", 0x0171: "Amazon", 0x0310: "SGL Italia",
    0x027D: "Huawei", 0x058E: "Meta", 0x0822: "Inkbird", 0x0131: "Cypress", 0x000F: "Broadcom",
    0x001D: "Qualcomm", 0x0001: "Nokia", 0x0002: "Intel", 0x0118: "Radius", 0x0002E: "Xiaomi (MiBeacon)",
}
