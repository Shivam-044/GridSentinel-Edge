#pragma once
// Copy this file to secrets.h and fill in local values. Never commit secrets.h.
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"
#define GATEWAY_URL "http://192.168.1.50:8000"

// Use the same random token as GRID_SENTINEL_API_TOKEN on the gateway laptop.
// Generate one with: python -c "import secrets; print(secrets.token_urlsafe(32))"
#define API_TOKEN "PASTE_THE_SAME_32_PLUS_CHARACTER_TOKEN_HERE"
