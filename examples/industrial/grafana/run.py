"""Serve one trusted training dashboard locally. Windows and macOS verification pending."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, required=True, help="extracted Grafana directory")
    parser.add_argument("--infinity", type=Path, help="extracted signed Infinity plugin directory")
    parser.add_argument("dashboard", type=Path, help="trusted dashboard.json or node-red.json")
    args = parser.parse_args()
    home = args.home.resolve()
    executable = home / "bin" / ("grafana.exe" if os.name == "nt" else "grafana")
    if not executable.is_file() or not (home / "conf/defaults.ini").is_file():
        parser.error("Choose the Grafana home containing bin and conf/defaults.ini")
    try:
        content = args.dashboard.read_text(encoding="utf-8")
        uid = json.loads(content)["uid"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(f"Cannot read a training dashboard: {exc}")
    if uid not in ("cis-demo-history", "cis-demo-node-red"):
        parser.error("Expected a DemoMeter dashboard")
    network = uid == "cis-demo-node-red"
    if network and not (args.infinity and (args.infinity / "MANIFEST.txt").is_file() and
                        (args.infinity / "plugin.json").is_file()):
        parser.error("The Node-RED dashboard requires --infinity with the signed plugin directory")

    with tempfile.TemporaryDirectory(prefix="cis-grafana-") as name:
        folder = Path(name).resolve()
        config = folder / "provisioning"
        for component in ("alerting", "dashboards", "datasources", "plugins", "access-control"):
            (config / component).mkdir(parents=True)
        (folder / "boards").mkdir()
        (folder / "boards/meter.json").write_text(content, encoding="utf-8")
        provider = {"name": "Local training", "type": "file", "disableDeletion": True,
                    "options": {"path": (folder / "boards").as_posix()}}
        (config / "dashboards/meter.yaml").write_text(
            json.dumps({"apiVersion": 1, "providers": [provider]}), encoding="utf-8")
        source = "infinity.yaml" if network else "testdata.yaml"
        shutil.copyfile(HERE / source, config / "datasources" / source)
        plugins = folder / "plugins"
        plugins.mkdir()
        if network:
            shutil.copytree(args.infinity, plugins / "yesoreyeram-infinity-datasource")

        # Use an empty config and a new local SQLite profile even with an existing installation.
        ini = folder / "demo.ini"
        ini.touch()
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GF_")}
        env.update(GF_PATHS_DATA=str(folder / "data"), GF_PATHS_LOGS=str(folder / "logs"),
                   GF_PATHS_PLUGINS=str(plugins), GF_PATHS_PROVISIONING=str(config),
                   GF_SERVER_HTTP_ADDR="127.0.0.1", GF_SERVER_HTTP_PORT="13000",
                   GF_SERVER_DOMAIN="127.0.0.1", GF_AUTH_ANONYMOUS_ENABLED="true",
                   GF_AUTH_ANONYMOUS_ORG_ROLE="Viewer", GF_SECURITY_DISABLE_INITIAL_ADMIN_CREATION="true",
                   GF_PLUGINS_PREINSTALL_DISABLED="true", GF_ANALYTICS_REPORTING_ENABLED="false",
                   GF_ANALYTICS_CHECK_FOR_UPDATES="false", GF_ANALYTICS_CHECK_FOR_PLUGIN_UPDATES="false")
        print(f"Open http://127.0.0.1:13000/d/{uid}/meter?kiosk&theme=light once Grafana is ready.",
              flush=True)
        try:
            result = subprocess.run([executable, "server", "--homepath", home, "--config", ini],
                                    cwd=folder, env=env)
        except KeyboardInterrupt:
            return
        if result.returncode:
            raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
