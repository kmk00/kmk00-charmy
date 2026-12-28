"""Testy skryptów pulpitu (M3-06): install-desktop.sh (XDG wpis/ikona/skrót/autostart) i install-envs.sh."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
INSTALL_DESKTOP = REPO_ROOT / "scripts" / "install-desktop.sh"
INSTALL_ENVS = REPO_ROOT / "scripts" / "install-envs.sh"
PACKAGE_SH = REPO_ROOT / "scripts" / "package.sh"


def _run(script: Path, args: list[str], env_extra: dict[str, str]) -> subprocess.CompletedProcess:
    env = {**os.environ, **env_extra}
    return subprocess.run(["bash", str(script), *args], capture_output=True, text=True, env=env, timeout=30)


def _xdg_env(tmp_path: Path) -> dict[str, str]:
    return {
        "HOME": str(tmp_path / "home"),
        "XDG_DATA_HOME": str(tmp_path / "data-home"),
        "XDG_CONFIG_HOME": str(tmp_path / "config-home"),
    }


def test_scripts_are_executable_and_help_works(tmp_path: Path) -> None:
    assert os.access(INSTALL_DESKTOP, os.X_OK), "install-desktop.sh musi mieć bit +x"
    assert os.access(INSTALL_ENVS, os.X_OK), "install-envs.sh musi mieć bit +x"
    for script in (INSTALL_DESKTOP, INSTALL_ENVS):
        res = _run(script, ["--help"], _xdg_env(tmp_path))
        assert res.returncode == 0, res.stderr
        assert "Użycie" in res.stdout or "scripts/" in res.stdout
        assert "nieznany argument" not in res.stdout + res.stderr

    bad = _run(INSTALL_DESKTOP, ["--krzak"], _xdg_env(tmp_path))
    assert bad.returncode == 2 and "nieznany argument" in bad.stderr
    bad2 = _run(INSTALL_ENVS, ["--krzak"], _xdg_env(tmp_path))
    assert bad2.returncode == 2 and "nieznany argument" in bad2.stderr


def test_install_desktop_menu_entry_icon_and_status(tmp_path: Path) -> None:
    env = _xdg_env(tmp_path)
    data_home = Path(env["XDG_DATA_HOME"])
    desktop_file = data_home / "applications" / "charmy.desktop"
    icon_file = data_home / "icons" / "hicolor" / "256x256" / "apps" / "charmy.png"

    res = _run(INSTALL_DESKTOP, [], env)
    assert res.returncode == 0, res.stderr
    assert desktop_file.is_file() and icon_file.is_file()
    # domyślnie NIE włącza autostartu
    autostart_file = Path(env["XDG_CONFIG_HOME"]) / "autostart" / "charmy.desktop"
    assert not autostart_file.exists()

    text = desktop_file.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[0] == "[Desktop Entry]"
    assert "Type=Application" in lines and "Name=Charmy" in lines and "Icon=charmy" in lines
    assert f'Exec="{REPO_ROOT}/scripts/run.sh"' in lines
    assert f"Path={REPO_ROOT}" in lines
    assert "Terminal=false" in lines and "Categories=AudioVideo;Utility;" in lines
    assert "StartupWMClass=charmy" in lines
    assert "X-GNOME-Autostart" not in text  # to wpis menu, nie autostart
    assert icon_file.read_bytes() == (REPO_ROOT / "apps/desktop/build/icon.png").read_bytes()
    # skrypt run.sh musi być wykonywalny
    assert os.access(REPO_ROOT / "scripts" / "run.sh", os.X_OK)

    st = _run(INSTALL_DESKTOP, ["--status"], env)
    assert st.returncode == 0
    assert f"menu: zainstalowany ({desktop_file})" in st.stdout
    assert "ikona: zainstalowany" in st.stdout
    assert "autostart: brak" in st.stdout


def test_install_desktop_autostart_toggle_and_uninstall(tmp_path: Path) -> None:
    env = _xdg_env(tmp_path)
    data_home = Path(env["XDG_DATA_HOME"])
    config_home = Path(env["XDG_CONFIG_HOME"])
    desktop_file = data_home / "applications" / "charmy.desktop"
    icon_file = data_home / "icons" / "hicolor" / "256x256" / "apps" / "charmy.png"
    autostart_file = config_home / "autostart" / "charmy.desktop"

    # --autostart: menu + ikona + autostart
    res = _run(INSTALL_DESKTOP, ["--autostart"], env)
    assert res.returncode == 0, res.stderr
    assert desktop_file.is_file() and autostart_file.is_file()
    auto_text = autostart_file.read_text(encoding="utf-8")
    assert "X-GNOME-Autostart-enabled=true" in auto_text
    assert "X-GNOME-Autostart-Delay=8" in auto_text
    assert f'Exec="{REPO_ROOT}/scripts/run.sh"' in auto_text
    assert "X-GNOME-Autostart" not in desktop_file.read_text(encoding="utf-8")

    st = _run(INSTALL_DESKTOP, ["--status"], env)
    assert "autostart: zainstalowany" in st.stdout

    # --no-autostart: usuwa tylko autostart, menu zostaje
    res2 = _run(INSTALL_DESKTOP, ["--no-autostart"], env)
    assert res2.returncode == 0
    assert not autostart_file.exists() and desktop_file.is_file()

    # ponowny --autostart i --uninstall: sprząta wszystko
    assert _run(INSTALL_DESKTOP, ["--autostart"], env).returncode == 0
    assert autostart_file.is_file()
    res3 = _run(INSTALL_DESKTOP, ["--uninstall"], env)
    assert res3.returncode == 0
    assert not desktop_file.exists() and not icon_file.exists() and not autostart_file.exists()
    st2 = _run(INSTALL_DESKTOP, ["--status"], env)
    assert "menu: brak" in st2.stdout and "autostart: brak" in st2.stdout

    # idempotencja: dwukrotna instalacja nie psuje plików
    assert _run(INSTALL_DESKTOP, [], env).returncode == 0
    first = desktop_file.read_text(encoding="utf-8")
    assert _run(INSTALL_DESKTOP, [], env).returncode == 0
    assert desktop_file.read_text(encoding="utf-8") == first


def test_install_desktop_shortcut_for_double_click(tmp_path: Path) -> None:
    env = {**_xdg_env(tmp_path), "CHARMY_DESKTOP_DIR": str(tmp_path / "Pulpit")}
    desktop_dir = tmp_path / "Pulpit"
    shortcut = desktop_dir / "Charmy.desktop"
    icon_file = Path(env["XDG_DATA_HOME"]) / "icons" / "hicolor" / "256x256" / "apps" / "charmy.png"

    res = _run(INSTALL_DESKTOP, [], env)
    assert res.returncode == 0, res.stderr
    assert shortcut.is_file()
    assert os.access(shortcut, os.X_OK), "skrót na pulpicie musi być wykonywalny do dwukliku"
    text = shortcut.read_text(encoding="utf-8")
    assert f'Exec="{REPO_ROOT}/scripts/run.sh"' in text
    assert f"Path={REPO_ROOT}" in text
    assert f"Icon={icon_file}" in text
    assert "Terminal=false" in text
    assert "X-GNOME-Autostart" not in text

    st = _run(INSTALL_DESKTOP, ["--status"], env)
    assert f"skrót na pulpicie: zainstalowany ({shortcut})" in st.stdout

    # --uninstall sprząta też skrót z pulpitu
    assert _run(INSTALL_DESKTOP, ["--uninstall"], env).returncode == 0
    assert not shortcut.exists()

    # --no-desktop: tylko menu + ikona, bez skrótu na pulpicie
    env2 = {**_xdg_env(tmp_path / "second"), "CHARMY_DESKTOP_DIR": str(tmp_path / "second" / "Pulpit")}
    res2 = _run(INSTALL_DESKTOP, ["--no-desktop"], env2)
    assert res2.returncode == 0, res2.stderr
    assert not (tmp_path / "second" / "Pulpit" / "Charmy.desktop").exists()
    assert (Path(env2["XDG_DATA_HOME"]) / "applications" / "charmy.desktop").is_file()


def test_install_envs_print_plan(tmp_path: Path) -> None:
    env = _xdg_env(tmp_path)
    base = _run(INSTALL_ENVS, ["--print-plan"], env)
    assert base.returncode == 0, base.stderr
    assert "uv sync --project services/core --extra asr" in base.stdout
    assert "services/tts-qwen" not in base.stdout and "ts-voxcpm" not in base.stdout and "npm install" not in base.stdout
    assert "bez wykonywania" in base.stdout

    allp = _run(INSTALL_ENVS, ["--all", "--print-plan"], env)
    assert allp.returncode == 0, allp.stderr
    assert "uv sync --project services/core --extra asr" in allp.stdout
    assert "uv sync --project services/tts-qwen" in allp.stdout
    assert "npm install --no-audit --no-fund" in allp.stdout
    assert "npm run build" in allp.stdout
    # VoxCPM2 tylko jeśli projekt istnieje w repo
    if (REPO_ROOT / "services" / "tts-voxcpm" / "pyproject.toml").is_file():
        assert "uv sync --project services/tts-voxcpm" in allp.stdout

    desk = _run(INSTALL_ENVS, ["--desktop", "--print-plan"], env)
    assert desk.returncode == 0
    assert "npm install" in desk.stdout and "services/tts-qwen" not in desk.stdout


def test_package_script_print_plan_and_config(tmp_path: Path) -> None:
    assert os.access(PACKAGE_SH, os.X_OK), "package.sh musi mieć bit +x"
    res = _run(PACKAGE_SH, ["--print-plan"], _xdg_env(tmp_path))
    assert res.returncode == 0, res.stderr
    assert "electron-builder --linux AppImage deb --publish never" in res.stdout
    assert "npm run build" in res.stdout and "release/" in res.stdout

    only_deb = _run(PACKAGE_SH, ["--deb", "--print-plan"], _xdg_env(tmp_path))
    assert only_deb.returncode == 0
    assert "electron-builder --linux deb --publish never" in only_deb.stdout
    assert "AppImage" not in only_deb.stdout.split("electron-builder")[1].split("\n")[0]

    dirp = _run(PACKAGE_SH, ["--dir", "--print-plan"], _xdg_env(tmp_path))
    assert dirp.returncode == 0 and "electron-builder --linux dir --publish never" in dirp.stdout

    bad = _run(PACKAGE_SH, ["--zip"], _xdg_env(tmp_path))
    assert bad.returncode == 2 and "nieznany argument" in bad.stderr

    # konfiguracja electron-buildera zawiera runtime i seed danych
    cfg = (REPO_ROOT / "apps" / "desktop" / "electron-builder.yml").read_text(encoding="utf-8")
    for needle in ("productName: Charmy", "AppImage", "deb", "extraResources:", "root/services/core", "root/packs/companions", "seed-data/voices/placeholder", "asarUnpack:"):
        assert needle in cfg, f"brak {needle!r} w electron-builder.yml"
    pkg = (REPO_ROOT / "apps" / "desktop" / "package.json").read_text(encoding="utf-8")
    assert '"package": "npm run build && electron-builder --linux AppImage deb --publish never"' in pkg
    # spakowana aplikacja używa katalogu użytkownika na runtime i dane
    main_src = (REPO_ROOT / "apps" / "desktop" / "src" / "main" / "main.ts").read_text(encoding="utf-8")
    assert "PACKAGED_HOME = path.join(XDG_DATA_HOME, 'charmy')" in main_src
    assert "seedPackagedHome()" in main_src and "seed-data" in main_src
