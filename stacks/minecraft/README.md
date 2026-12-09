# Paper, Geyser, Floodgate, and playit

This Komodo stack runs a Paper server for Minecraft Java and Bedrock crossplay:

```text
Java clients ─> playit Java tunnel ────────────────> playit agent ─> Paper :25565
Bedrock clients ─> playit Bedrock NetherNet tunnel ─> playit agent ─> Geyser :19132 ─> Paper
```

Paper loads three plugins on startup:

- **Geyser** translates Bedrock clients to the Java server.
- **Floodgate** lets Xbox-authenticated Bedrock players join without owning or
  signing into a Java account. Paper's `online-mode` remains enabled.
- **Minecraft Prometheus Exporter** exposes TPS, tick duration, JVM, chunk,
  entity, and player metrics on an internal HTTP listener.

Geyser and Floodgate use their official `latest` download endpoints because
Bedrock clients update automatically. The metrics exporter is pinned to 3.1.2.
The playit agent is pinned to 2.1.0 by tag and multi-architecture digest.

## First-time setup

### 1. Initialize the disposable data directory

The old world is not migrated. To erase it before deploying, run on Lovelace as
the rootless Docker user:

```bash
cd stacks/minecraft
MINECRAFT_PLAYIT_SECRET_KEY=reset-only docker compose down
sudo rm -rf /mnt/tank/minecraft
sudo install -d -o "$(id -u)" -g "$(id -g)" /mnt/tank/minecraft
```

This is deliberately destructive. Do not run it after creating a world you want
to keep.

Create `MINECRAFT_PLAYIT_SECRET_KEY` in Komodo and mark it secret. Use the secret
for the playit agent that will own both tunnels, then deploy the `minecraft`
stack. The first Paper start downloads the plugins and creates their configs.
No router port forwarding or inbound Internet firewall rule is needed.

### 2. Configure the playit tunnels

Follow [playit's Geyser guide](https://playit.gg/support/use-geyser-with-playit/).
The containers share a private `playit` network, so `localhost` in the playit
agent would be wrong.

1. Create a **Minecraft Java** tunnel. Set its local/origin address to
   `minecraft:25565` and use TCP.
2. Create a separate **Minecraft Bedrock (NetherNet)** tunnel. When a local or
   origin address is requested, use `minecraft:19132`. Do not substitute a
   generic UDP tunnel for the currently recommended NetherNet setup.
3. In the Bedrock tunnel, open **Configuration help → Geyser**. Copy the exact
   generated settings into the `bedrock:` section of
   `/mnt/tank/minecraft/plugins/Geyser-Spigot/config.yml`. These values are
   account/tunnel-specific and therefore are not committed to this repository.
4. Leave `remote.address: auto`. With Floodgate installed, Geyser automatically
   uses Floodgate authentication to the local Paper server.
5. Restart the Minecraft container and check its logs. Geyser should register
   with playit's external signaling service. Do not enable PROXY protocol
   independently; use exactly what playit's configuration help requests.

Bedrock players add a server using the Bedrock tunnel's public hostname and the
port shown by playit (normally `19132`). Java players use the separate Java
tunnel hostname and port.

Set the Komodo variable `MINECRAFT_BEDROCK_MONITOR_SERVER` to the Bedrock
tunnel's `<hostname>:<port>` and redeploy the stack. You may mark it secret to
hide it in Komodo. The repository deliberately defaults to
`bedrock.example.invalid:19132`, which keeps the real hostname out of Git but
reports Bedrock as offline until you set the variable.

The published LAN ports `192.168.1.219:25565/tcp` and
`192.168.1.219:19132/tcp+udp` are optional conveniences for local players.
Current NetherNet signaling uses TCP; RakNet uses UDP. playit uses only
outbound connections from the agent.

### 3. Whitelist and test every player

Keep both `ONLINE_MODE` and the whitelist enabled. Java and Floodgate identities
have different UUIDs, so adding only a Java username does not whitelist a
Bedrock player. Floodgate provides `fwhitelist` to resolve the Xbox identity and
add it to Paper's whitelist.

Run `docker ps` to confirm the container name, then open RCON (normally):

```bash
docker exec -i minecraft-minecraft-1 rcon-cli
```

Add each player, quoting Xbox gamertags that contain spaces:

```text
whitelist add JavaProfileName
fwhitelist add XboxGamertag
```

Use `whitelist list` to verify the entries and `fwhitelist remove XboxGamertag`
to revoke a Bedrock player. Grant operator access only to a trusted Java account
with `op JavaProfileName`.

Test one Java and one Bedrock client through their public playit addresses.
The public Bedrock probe covers its tunnel, but the local Java probe does not
cover the public Java route. Real-client checks remain the final acceptance test.

## Security and operations

- Never set `ONLINE_MODE=false` to work around Geyser or whitelist issues.
- RCON and both metrics endpoints are not exposed through Caddy. Metrics bind
  only to host loopback; RCON remains inside the container.
- Restrict Docker and Komodo access to trusted operators. Rotate the playit
  secret if exposed.
- Use `docker logs minecraft-playit-1` for tunnel/agent errors and
  `docker logs minecraft-minecraft-1` for Paper, Geyser, and Floodgate errors.
- Recreate the Minecraft container to refresh Geyser/Floodgate. Review Paper,
  playit, image, and metrics-exporter updates before deployment. After changing
  Geyser's playit config, restart Minecraft rather than only the agent.
- The world is stored at `/mnt/tank/minecraft`. Add it to backups if it stops
  being disposable.

## Monitoring

Two exporters listen on Lovelace host loopback:

| Endpoint | Job | Data |
| --- | --- | --- |
| `127.0.0.1:9225/metrics` | `minecraft` | Separate Java and Bedrock health, response time, players, and capacity from `mc-monitor` |
| `127.0.0.1:9226/metrics` | `minecraft-server` | Paper TPS, tick duration, JVM memory, entities, chunks, and players |

`mc-monitor` queries Java internally and Bedrock through the public NetherNet
tunnel. The Bedrock probe therefore covers DNS, playit routing, external
signaling, and Geyser's response. External signaling disables Geyser's local
join endpoint, so probing `minecraft:19132` would incorrectly report Bedrock as
offline. If a new Bedrock tunnel receives a different hostname, update the
`MINECRAFT_BEDROCK_MONITOR_SERVER` Komodo variable and redeploy. Java player counts
include logged-in Floodgate players, but these exporters do not provide a
reliable Java/Bedrock player-name breakdown.

The exporter's listener and metric selection are managed in
[`plugins/PrometheusExporter/config.yml`](plugins/PrometheusExporter/config.yml).
The image synchronizes that file into Paper's data directory on every deployment.
Change the repository file rather than editing the generated copy. Per-player
name/statistic metrics stay disabled to avoid high-cardinality series and extra
player tracking. Empty worlds may have a metric family description but no entity
samples until an entity is loaded; this is normal exporter behavior.

Lovelace uses a custom Prometheus config. Retain its existing `minecraft` job
for port 9225 and add this scrape job:

```yaml
- job_name: minecraft-server
  static_configs:
    - targets: ['127.0.0.1:9226']
      labels:
        server_name: lovelace
```

Then reload Prometheus:

```bash
curl -X POST http://127.0.0.1:9090/-/reload
```

`up{job="minecraft"}` and `up{job="minecraft-server"}` measure exporter scrape
health. `minecraft_status_healthy{server_edition="java"}` and
`minecraft_status_healthy{server_edition="bedrock"}` measure the game listeners.

### Alerts

[`minecraft.rules.yml`](minecraft.rules.yml) contains alerts for offline game
listeners, failed Paper exporter scrapes, sustained low TPS, high tick time, and
high JVM heap use. Install and reload it on Lovelace:

```bash
install -m 0644 stacks/minecraft/minecraft.rules.yml \
  /mnt/tank/prometheus/rules/minecraft.rules.yml
curl -X POST http://127.0.0.1:9090/-/reload
```

The playit agent has no Prometheus endpoint in this stack. Use its container
logs, the playit account tunnel status, and real-client checks for tunnel
observability. Host/container CPU, memory, restart, and disk alerts remain the
responsibility of the existing system exporters.

### Grafana dashboard

Import [`grafana-dashboard.json`](grafana-dashboard.json) under
**Dashboards → New → Import**, select Prometheus, and replace the existing
dashboard with UID `minecraft-server-overview`. It includes separate
Java/Bedrock status, combined players, response time, TPS, tick duration, JVM
memory, chunks, entities, and scrape health.

The dashboard is available at
`/d/minecraft-server-overview/minecraft-server-overview` after import.

## References

- [playit: Setting up Geyser with playit](https://playit.gg/support/use-geyser-with-playit/)
- [playit agent Docker documentation](https://github.com/playit-cloud/playit-agent#docker)
- [Geyser setup](https://geysermc.org/wiki/geyser/setup/)
- [Floodgate Paper/Spigot setup](https://geysermc.org/wiki/floodgate/setup/paper-spigot/)
- [itzg Paper image](https://docker-minecraft-server.readthedocs.io/en/latest/types-and-platforms/server-types/paper/)
- [mc-monitor Prometheus exporter](https://github.com/itzg/mc-monitor#monitoring-a-server-with-prometheus)
- [Minecraft Prometheus Exporter](https://github.com/sladkoff/minecraft-prometheus-exporter)
