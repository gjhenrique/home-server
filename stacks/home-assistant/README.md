# BILRESA scroll wheel (E2490 / `09BA`) with ZHA

The wheel sends `on`/`off` for single clicks and an IKEA Scenes command for multi-clicks. It does **not** send two `on`/`off` events for a double click. The [ZHA quirk](custom_zha_quirks/ikea_bilresa_scroll.py) decodes the command without changing the wheel's level-control cluster. The [click blueprint](blueprints/automation/local/bilresa_scroll_clicks.yaml) uses endpoint 1 and distinguishes:

| Gesture | Event | Action |
| --- | --- | --- |
| Single | cluster 6, `on` or `off` | Next live lamp favorite |
| Double | cluster 5, `press`, params `256, 13, 0` | Turn lamp off |
| Triple | cluster 5, `press`, params `257, 13, 0` | Ignored |

Scrolling remains in the existing brightness automation (1% floor). No click timer is needed. See the [E2490 action mapping](https://www.zigbee2mqtt.io/devices/E2490.html#action-mapping).

## Install or update

1. Copy `custom_components/light_favorites/`, `custom_zha_quirks/ikea_bilresa_scroll.py`, and `blueprints/automation/local/bilresa_scroll_clicks.yaml` to the corresponding paths under `${EXT_PATH}/homeassistant/` on the Compose host (mounted as `/config`). If ZHA already uses a custom quirks folder, put the Python file there instead.
2. In `/config/configuration.yaml`, enable the following (merge with existing keys, do not duplicate them), check the configuration, and restart **Home Assistant**:

   ```yaml
   light_favorites:
   zha:
     custom_quirks_path: /config/custom_zha_quirks
   ```

3. Create an automation from **IKEA BILRESA scroll wheel – lamp clicks (ZHA)** and select the wheel, lamp, and counter helper used to remember the next color. Replace/disable any old click-timing automation for that wheel; keep the separate scroll automation. On `lisa` reuse `ikea_09ba_lampada_colorida_clicks` and `counter.ikea_09ba_favorite_color_index`.
4. With the lamp on, double-click without rotating. The click trace should select the `double` trigger and run `light.turn_off`. A triple-click should not start a trace. If troubleshooting, listen for `zha_event` and check the cluster, command, and `params` above.

`light_favorites.get` reads the lamp’s current ordered favorites from the entity registry on every single click. It needs no API token; if the list is empty, the single click does nothing. No favorites are stored in the blueprint.
